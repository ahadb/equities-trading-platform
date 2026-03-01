"""Blotter Service - Query-based derived state projection for trades and executions"""

from typing import List, Optional

import psycopg2
from psycopg2.extensions import connection

from ..db.connection import get_db_connection, return_db_connection
from ..interfaces.services import BlotterService as IBlotterService
from ..logging_config import get_logger
from ..models.execution import Execution

logger = get_logger(__name__)


class BlotterService(IBlotterService):
    """
    Blotter Service - Query-based projection of trades and executions.

    Queries database to get trades with aggregated execution data:
    - Trades with aggregated execution data
    - Executions list
    - Calculated fields: filled_qty, avg_fill_price, status (from trades table)
    """

    def __init__(self, event_bus=None):
        """
        Initialize the Blotter Service.

        Args:
            event_bus: Optional event bus (kept for compatibility, not used in query-based approach)
        """
        # Event bus is optional - we don't need it for query-based approach
        # but keep it for API compatibility
        pass

    async def start(self) -> None:
        """Start the blotter service (no-op for query-based approach)."""
        logger.info("BlotterService started (query-based, no subscriptions needed)")

    async def stop(self) -> None:
        """Stop the blotter service (no-op for query-based approach)."""
        logger.info("BlotterService stopped")

    def _get_connection(self) -> connection:
        """Get database connection."""
        return get_db_connection()

    def _return_connection(self, conn: connection) -> None:
        """Return database connection to pool."""
        return_db_connection(conn)

    async def get_blotter(self, book_id: Optional[str] = None) -> List[dict]:
        """
        Get blotter view (trades with aggregated execution data).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of blotter entries with:
            - trade_id, book_id, symbol, side, qty, limit_price
            - filled_qty (aggregated from executions)
            - avg_fill_price (weighted average)
            - status (PENDING, PARTIALLY_FILLED, FILLED, CANCELLED)
        """
        conn = None
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                # Query trades with aggregated execution data
                # Calculate filled_qty and weighted average fill price
                query = """
                    SELECT 
                        t.trade_id,
                        t.book_id,
                        t.symbol,
                        t.side,
                        t.qty,
                        t.limit_price,
                        t.status,
                        t.ts,
                        t.counterparty_id,
                        t.borrow_qty,
                        t.borrow_rate_bps,
                        t.locate_id,
                        COALESCE(SUM(e.qty), 0) as filled_qty,
                        CASE 
                            WHEN SUM(e.qty) > 0 THEN 
                                ROUND(SUM(e.qty * e.price)::numeric / SUM(e.qty)::numeric, 2)
                            ELSE NULL
                        END as avg_fill_price
                    FROM trades t
                    LEFT JOIN executions e ON t.trade_id = e.trade_id
                """
                
                params = []
                if book_id:
                    query += " WHERE t.book_id = %s"
                    params.append(book_id)
                
                query += " GROUP BY t.trade_id, t.book_id, t.symbol, t.side, t.qty, t.limit_price, t.status, t.ts, t.counterparty_id, t.borrow_qty, t.borrow_rate_bps, t.locate_id"
                query += " ORDER BY t.ts DESC"
                
                cur.execute(query, params)
                rows = cur.fetchall()
                
                # Convert rows to blotter entries
                blotter_entries = []
                for row in rows:
                    blotter_entries.append({
                        "trade_id": str(row[0]),
                        "book_id": row[1],
                        "symbol": row[2],
                        "side": row[3],
                        "qty": row[4],
                        "limit_price": float(row[5]) if row[5] else None,
                        "status": row[6],
                        "ts": row[7].isoformat() if row[7] else None,
                        "counterparty_id": row[8],
                        "borrow_qty": row[9],
                        "borrow_rate_bps": row[10],
                        "locate_id": row[11],
                        "filled_qty": int(row[12]),
                        "avg_fill_price": float(row[13]) if row[13] else None,
                    })
                
                return blotter_entries
                
        except Exception as e:
            logger.error(f"Failed to get blotter: {e}", exc_info=True)
            raise Exception(f"Failed to get blotter: {e}") from e
        finally:
            if conn:
                self._return_connection(conn)

    async def get_executions(self, book_id: Optional[str] = None) -> List[Execution]:
        """
        Get executions list (raw fills).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of executions
        """
        conn = None
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                if book_id:
                    # Join with trades to filter by book_id
                    query = """
                        SELECT 
                            e.exec_id,
                            e.trade_id,
                            e.symbol,
                            e.qty,
                            e.price,
                            e.ts
                        FROM executions e
                        INNER JOIN trades t ON e.trade_id = t.trade_id
                        WHERE t.book_id = %s
                        ORDER BY e.ts DESC
                    """
                    cur.execute(query, (book_id,))
                else:
                    # Get all executions
                    query = """
                        SELECT 
                            exec_id,
                            trade_id,
                            symbol,
                            qty,
                            price,
                            ts
                        FROM executions
                        ORDER BY ts DESC
                    """
                    cur.execute(query)
                
                rows = cur.fetchall()
                
                # Convert rows to Execution models
                executions = []
                for row in rows:
                    executions.append(
                        Execution(
                            exec_id=row[0],
                            trade_id=row[1],
                            symbol=row[2],
                            qty=row[3],
                            price=float(row[4]),
                            ts=row[5],
                        )
                    )
                
                return executions
                
        except Exception as e:
            logger.error(f"Failed to get executions: {e}", exc_info=True)
            raise Exception(f"Failed to get executions: {e}") from e
        finally:
            if conn:
                self._return_connection(conn)

