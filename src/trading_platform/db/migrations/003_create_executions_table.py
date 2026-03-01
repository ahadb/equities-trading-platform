"""Migration 003: Create executions table"""


def up(conn):
    """
    Create executions table to store trade fills/executions.
    
    Executions are persisted when ExecutionCreated events occur.
    Used by Blotter and Position/P&L services for querying.
    """
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                exec_id UUID PRIMARY KEY,
                trade_id UUID NOT NULL,
                book_id VARCHAR(100) NOT NULL,
                symbol VARCHAR(10) NOT NULL,
                side VARCHAR(10) NOT NULL CHECK (side IN ('BUY', 'SELL')),
                qty INTEGER NOT NULL CHECK (qty > 0),
                price DECIMAL(15, 2) NOT NULL CHECK (price > 0),
                ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_execution_trade 
                    FOREIGN KEY (trade_id) 
                    REFERENCES trades(trade_id) 
                    ON DELETE CASCADE
            )
        """)
        
        # Index on trade_id for fast joins with trades table
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_trade_id 
            ON executions(trade_id)
        """)
        
        # Index on book_id and symbol for position queries
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_book_symbol 
            ON executions(book_id, symbol)
        """)
        
        # Index on symbol and timestamp for time-based queries
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_symbol_ts 
            ON executions(symbol, ts)
        """)
        
        # Index on timestamp for time-based queries
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_ts 
            ON executions(ts)
        """)


def down(conn):
    """Drop executions table and indexes."""
    with conn.cursor() as cur:
        cur.execute("DROP INDEX IF EXISTS idx_executions_ts")
        cur.execute("DROP INDEX IF EXISTS idx_executions_symbol_ts")
        cur.execute("DROP INDEX IF EXISTS idx_executions_trade_id")
        cur.execute("DROP TABLE IF EXISTS executions")

