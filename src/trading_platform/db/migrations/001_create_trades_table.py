"""Migration 001: Create trades table"""


def up(conn):
    """
    Apply migration.
    
    Note: Does NOT commit. The migrator handles the transaction commit.
    """
    with conn.cursor() as cur:
        # Create trades table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                trade_id UUID PRIMARY KEY,
                book_id VARCHAR(100) NOT NULL,
                symbol VARCHAR(50) NOT NULL,
                side VARCHAR(10) NOT NULL CHECK (side IN ('BUY', 'SELL')),
                qty INTEGER NOT NULL CHECK (qty > 0),
                limit_price DECIMAL(20, 4),
                status VARCHAR(20) NOT NULL DEFAULT 'PENDING' 
                    CHECK (status IN ('PENDING', 'BOOKED', 'PARTIALLY_FILLED', 'FILLED', 'CANCELLED')),
                ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                
                -- Prime/borrow metadata (optional)
                counterparty_id VARCHAR(100),
                borrow_qty INTEGER CHECK (borrow_qty >= 0),
                borrow_rate_bps INTEGER CHECK (borrow_rate_bps >= 0),
                locate_id VARCHAR(100),
                
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_trades_book_id ON trades(book_id)
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol)
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_trades_created_at ON trades(created_at)
        """)
    # Note: No commit here - migrator handles transaction


def down(conn):
    """
    Rollback migration.
    
    Note: Does NOT commit. The migrator handles the transaction commit.
    """
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS trades CASCADE")
    # Note: No commit here - migrator handles transaction

