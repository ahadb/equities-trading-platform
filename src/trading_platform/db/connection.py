"""Database connection management"""

import os
from typing import Optional

import psycopg2
from psycopg2 import pool
from psycopg2.extensions import connection
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

# Load .env file explicitly (pydantic-settings also does this, but being explicit)
load_dotenv()


class DatabaseConfig(BaseSettings):
    """Database configuration"""

    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    database: str = Field(default="trading_platform", description="Database name")
    user: str = Field(default="postgres", description="Database user")
    password: str = Field(default="postgres", description="Database password")
    min_connections: int = Field(default=1, description="Minimum connection pool size")
    max_connections: int = Field(default=10, description="Maximum connection pool size")

    class Config:
        env_prefix = "DB_"
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global connection pool
_connection_pool: Optional[pool.ThreadedConnectionPool] = None
_db_config: Optional[DatabaseConfig] = None


def get_db_config() -> DatabaseConfig:
    """Get database configuration from environment variables."""
    global _db_config
    if _db_config is None:
        _db_config = DatabaseConfig()
    return _db_config


def init_connection_pool(config: Optional[DatabaseConfig] = None) -> None:
    """
    Initialize the database connection pool.

    Args:
        config: Optional database config. If None, loads from environment.
    """
    global _connection_pool
    if _connection_pool is not None:
        return

    if config is None:
        config = get_db_config()

    try:
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=config.min_connections,
            maxconn=config.max_connections,
            host=config.host,
            port=config.port,
            database=config.database,
            user=config.user,
            password=config.password,
        )
        print(f"Database connection pool initialized ({config.min_connections}-{config.max_connections} connections)")
    except Exception as e:
        raise Exception(f"Failed to initialize connection pool: {e}") from e


def get_db_connection() -> connection:
    """
    Get a database connection from the pool.

    Returns:
        Database connection

    Raises:
        Exception: If connection pool is not initialized or connection fails
    """
    global _connection_pool
    if _connection_pool is None:
        init_connection_pool()

    try:
        return _connection_pool.getconn()
    except Exception as e:
        raise Exception(f"Failed to get database connection: {e}") from e


def return_db_connection(conn: connection) -> None:
    """
    Return a database connection to the pool.

    Args:
        conn: Database connection to return
    """
    global _connection_pool
    if _connection_pool is not None:
        _connection_pool.putconn(conn)


def close_connection_pool() -> None:
    """Close all connections in the pool."""
    global _connection_pool
    if _connection_pool is not None:
        _connection_pool.closeall()
        _connection_pool = None
        print("Database connection pool closed")

