"""Migration 002: Add client_trade_id for idempotency"""


def up(conn):
    """
    Apply migration.
    
    Note: Does NOT commit. The migrator handles the transaction commit.
    """
    with conn.cursor() as cur:
        # Add client_trade_id column
        cur.execute("""
            ALTER TABLE trades
            ADD COLUMN IF NOT EXISTS client_trade_id VARCHAR(100)
        """)

        # Create unique index for idempotency (allows NULL)
        cur.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_trades_client_trade_id 
            ON trades(client_trade_id) 
            WHERE client_trade_id IS NOT NULL
        """)
    # Note: No commit here - migrator handles transaction


def down(conn):
    """
    Rollback migration.
    
    Note: Does NOT commit. The migrator handles the transaction commit.
    """
    with conn.cursor() as cur:
        cur.execute("DROP INDEX IF EXISTS idx_trades_client_trade_id")
        cur.execute("ALTER TABLE trades DROP COLUMN IF EXISTS client_trade_id")
    # Note: No commit here - migrator handles transaction

