"""Migration system for tracking and applying database migrations"""

import importlib
import os
from pathlib import Path
from typing import List, Optional, Tuple

import psycopg2
from psycopg2.extensions import connection

from .connection import get_db_connection


def ensure_migrations_table(conn: connection) -> None:
    """Create migrations tracking table if it doesn't exist."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(50) PRIMARY KEY,
                applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                description TEXT
            )
        """)
    conn.commit()


def get_applied_migrations(conn: connection) -> List[str]:
    """Get list of applied migration versions."""
    ensure_migrations_table(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT version FROM schema_migrations ORDER BY version")
        return [row[0] for row in cur.fetchall()]


def record_migration(conn: connection, version: str, description: str = "") -> None:
    """
    Record that a migration has been applied.
    
    Note: Does NOT commit. Caller must commit the transaction.
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO schema_migrations (version, description) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (version, description),
        )


def parse_version(version_str: str) -> int:
    """
    Parse version string to integer for proper numeric comparison.
    
    Args:
        version_str: Version string (e.g., "001", "010", "100")
    
    Returns:
        Integer version for comparison
    
    Raises:
        ValueError: If version cannot be parsed as integer
    """
    try:
        return int(version_str)
    except ValueError:
        raise ValueError(f"Invalid migration version format: {version_str}. Must be numeric (e.g., '001', '010')")


def get_migration_files() -> List[Tuple[str, str]]:
    """
    Get all migration files sorted by version (numeric ordering).

    Returns:
        List of (version, file_path) tuples, sorted by numeric version
    """
    migrations_dir = Path(__file__).parent / "migrations"
    migrations = []

    for file_path in sorted(migrations_dir.glob("*.py")):
        if file_path.name == "__init__.py":
            continue

        # Extract version from filename (e.g., "001_create_trades_table.py" -> "001")
        version = file_path.stem.split("_")[0]
        # Validate version is numeric
        parse_version(version)  # Raises if invalid
        migrations.append((version, str(file_path)))

    # Sort by numeric version, not string
    migrations.sort(key=lambda x: parse_version(x[0]))
    return migrations


def load_migration_module(file_path: str):
    """Load a migration module dynamically."""
    # Get the module name from the file path
    # e.g., ".../migrations/001_create_trades_table.py" -> "trading_platform.db.migrations.001_create_trades_table"
    file_path_obj = Path(file_path)
    module_name = f"trading_platform.db.migrations.{file_path_obj.stem}"
    return importlib.import_module(module_name)


def run_migrations(
    connection: Optional[connection] = None, target_version: Optional[str] = None
) -> None:
    """
    Run all pending migrations.

    Args:
        connection: Optional database connection. If None, creates a new connection.
        target_version: Optional target version to migrate to. If None, runs all pending.
    """
    if connection is None:
        conn = get_db_connection()
        should_close = True
    else:
        conn = connection
        should_close = False

    try:
        ensure_migrations_table(conn)
        applied = set(get_applied_migrations(conn))
        migrations = get_migration_files()

        pending = [(v, p) for v, p in migrations if v not in applied]

        if target_version:
            target_version_int = parse_version(target_version)
            pending = [(v, p) for v, p in pending if parse_version(v) <= target_version_int]

        if not pending:
            print("No pending migrations")
            return

        print(f"Found {len(pending)} pending migration(s)")

        for version, file_path in pending:
            if target_version:
                target_version_int = parse_version(target_version)
                if parse_version(version) > target_version_int:
                    break

            print(f"Running migration {version}...")
            try:
                # Each migration runs in its own explicit transaction
                with conn.cursor() as cur:
                    cur.execute("BEGIN")
                migration = load_migration_module(file_path)
                migration.up(conn)
                record_migration(conn, version, getattr(migration, "__doc__", "") or "")
                # Commit the transaction (migration + record are atomic)
                conn.commit()
                print(f"Migration {version} applied successfully")
            except Exception as e:
                conn.rollback()
                raise Exception(f"Failed to apply migration {version}: {e}") from e

        print("All migrations applied successfully")

    except Exception as e:
        conn.rollback()
        raise Exception(f"Migration failed: {e}") from e
    finally:
        if should_close:
            conn.close()


def rollback_migration(version: str, connection: Optional[connection] = None) -> None:
    """
    Rollback a specific migration.

    Args:
        version: Version to rollback
        connection: Optional database connection. If None, creates a new connection.
    """
    if connection is None:
        conn = get_db_connection()
        should_close = True
    else:
        conn = connection
        should_close = False

    try:
        applied = get_applied_migrations(conn)
        if version not in applied:
            raise Exception(f"Migration {version} has not been applied")

        migrations = get_migration_files()
        migration_file = next((p for v, p in migrations if v == version), None)

        if not migration_file:
            raise Exception(f"Migration file for version {version} not found")

        print(f"Rolling back migration {version}...")
        migration = load_migration_module(migration_file)

        if not hasattr(migration, "down"):
            raise Exception(f"Migration {version} does not have a down() function")

        try:
            # Rollback runs in a single explicit transaction
            with conn.cursor() as cur:
                cur.execute("BEGIN")
            migration.down(conn)
            with conn.cursor() as cur:
                cur.execute("DELETE FROM schema_migrations WHERE version = %s", (version,))
            # Commit the transaction (rollback + record deletion are atomic)
            conn.commit()
            print(f"Migration {version} rolled back successfully")
        except Exception as e:
            conn.rollback()
            raise Exception(f"Failed to rollback migration {version}: {e}") from e

    except Exception as e:
        conn.rollback()
        raise Exception(f"Rollback failed: {e}") from e
    finally:
        if should_close:
            conn.close()


def get_migration_status(connection: Optional[connection] = None) -> None:
    """
    Show migration status.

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
        ensure_migrations_table(conn)
        applied = set(get_applied_migrations(conn))
        all_migrations = get_migration_files()

        print("\nMigration Status:")
        print("-" * 60)
        for version, file_path in all_migrations:
            status = "Applied" if version in applied else "Pending"
            print(f"{version:10} {status:15} {Path(file_path).name}")
        print("-" * 60)
        print(f"Total: {len(all_migrations)} migrations, {len(applied)} applied, {len(all_migrations) - len(applied)} pending")

    finally:
        if should_close:
            conn.close()

