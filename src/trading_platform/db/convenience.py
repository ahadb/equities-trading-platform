"""Convenience functions for database setup (legacy - use migrations instead)"""

from typing import Optional

import psycopg2

from .connection import get_db_connection
from .migrator import run_migrations


def create_tables(connection: Optional[psycopg2.extensions.connection] = None) -> None:
    """
    Create all database tables using migrations.

    This is a convenience function that runs all pending migrations.
    For production use, use the migration system directly.

    Args:
        connection: Optional database connection. If None, creates a new connection.
    """
    run_migrations(connection=connection)


def drop_tables(connection: Optional[psycopg2.extensions.connection] = None) -> None:
    """
    Drop all database tables (use with caution!).

    Note: This does not use migrations. For proper rollback, use rollback_migration().

    Args:
        connection: Optional database connection. If None, creates a new connection.
    """
    if connection is None:
        conn = get_db_connection()
        should_close = True
    else:
        conn = connection
        should_close = False

    try:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS trades CASCADE")
            cur.execute("DROP TABLE IF EXISTS schema_migrations CASCADE")
        conn.commit()
        print("Database tables dropped successfully")

    except Exception as e:
        conn.rollback()
        raise Exception(f"Failed to drop tables: {e}") from e
    finally:
        if should_close:
            conn.close()
