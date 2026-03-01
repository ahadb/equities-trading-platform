"""CLI tool for database migrations"""

import sys

from .connection import init_connection_pool, close_connection_pool
from .migrator import run_migrations, rollback_migration, get_migration_status


def main():
    """Run database migrations."""
    import argparse

    parser = argparse.ArgumentParser(description="Database migration tool")
    parser.add_argument(
        "action",
        choices=["up", "down", "status", "reset"],
        help="Action to perform: up (apply migrations), down (rollback), status, or reset",
    )
    parser.add_argument(
        "--version",
        help="Target version for up/down (optional)",
    )
    args = parser.parse_args()

    try:
        init_connection_pool()

        if args.action == "up":
            run_migrations(target_version=args.version)
        elif args.action == "down":
            if not args.version:
                print("Error: --version required for rollback", file=sys.stderr)
                sys.exit(1)
            confirm = input(f"Are you sure you want to rollback migration {args.version}? (yes/no): ")
            if confirm.lower() == "yes":
                rollback_migration(args.version)
            else:
                print("Cancelled")
        elif args.action == "status":
            get_migration_status()
        elif args.action == "reset":
            confirm = input("Are you sure you want to reset all tables? This will drop everything! (yes/no): ")
            if confirm.lower() == "yes":
                from .convenience import drop_tables
                drop_tables()
                run_migrations()
            else:
                print("Cancelled")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        close_connection_pool()


if __name__ == "__main__":
    main()
