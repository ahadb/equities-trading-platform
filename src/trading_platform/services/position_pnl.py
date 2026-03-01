"""Position and P&L Service - Query-based derived state projection for positions and profit/loss"""

from typing import Dict, List, Optional

import psycopg2
from psycopg2.extensions import connection

from ..db.connection import get_db_connection, return_db_connection
from ..interfaces.services import PositionPnlService as IPositionPnlService
from ..logging_config import get_logger

logger = get_logger(__name__)


class PositionPnlService(IPositionPnlService):
    """
    Position and P&L Service - Query-based projection of positions and profit/loss.

    Queries database to calculate:
    - Positions per (book_id, symbol) from executions
    - Average cost basis from executions
    - Unrealized P&L from positions and latest prices
    """

    def __init__(self, event_bus=None, tick_simulator=None):
        """
        Initialize the Position/P&L Service.

        Args:
            event_bus: Optional event bus (kept for compatibility, not used in query-based approach)
            tick_simulator: Optional TickSimulator to get latest prices (for unrealized P&L)
        """
        # Event bus is optional - we don't need it for query-based approach
        # but keep it for API compatibility
        self.tick_simulator = tick_simulator
        # Simple cache for latest prices (can be updated from TickSimulator or events)
        self._latest_prices: Dict[str, float] = {}

    async def start(self) -> None:
        """Start the position/P&L service (no-op for query-based approach)."""
        logger.info("PositionPnlService started (query-based, no subscriptions needed)")

    async def stop(self) -> None:
        """Stop the position/P&L service (no-op for query-based approach)."""
        logger.info("PositionPnlService stopped")

    def _get_connection(self) -> connection:
        """Get database connection."""
        return get_db_connection()

    def _return_connection(self, conn: connection) -> None:
        """Return database connection to pool."""
        return_db_connection(conn)

    def _get_latest_price(self, symbol: str) -> Optional[float]:
        """Get latest price for a symbol from TickSimulator or cache."""
        if self.tick_simulator:
            price = self.tick_simulator.get_current_price(symbol)
            if price:
                self._latest_prices[symbol] = price
                return price
        return self._latest_prices.get(symbol)

    async def get_positions(
        self, book_id: Optional[str] = None
    ) -> List[dict]:
        """
        Get positions per (book, symbol).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of position entries with:
            - book_id, symbol
            - position_qty (positive for long, negative for short)
            - avg_cost (weighted average cost basis)
            - last_price (from latest tick)
            - realized_pnl (simplified - 0 for MVP)
            - unrealized_pnl
        """
        conn = None
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                # Query positions from executions
                # Calculate position_qty: BUY increases position, SELL decreases
                # Calculate avg_cost: weighted average of execution prices
                query = """
                    SELECT 
                        e.book_id,
                        e.symbol,
                        SUM(CASE 
                            WHEN e.side = 'BUY' THEN e.qty 
                            ELSE -e.qty 
                        END) as position_qty,
                        SUM(e.qty * e.price) as total_cost,
                        SUM(e.qty) as total_executed_qty
                    FROM executions e
                """
                
                params = []
                if book_id:
                    query += " WHERE e.book_id = %s"
                    params.append(book_id)
                
                query += " GROUP BY e.book_id, e.symbol"
                query += " HAVING SUM(CASE WHEN e.side = 'BUY' THEN e.qty ELSE -e.qty END) != 0"
                query += " ORDER BY e.book_id, e.symbol"
                
                cur.execute(query, params)
                rows = cur.fetchall()
                
                # Convert rows to position entries
                positions = []
                for row in rows:
                    pos_book_id, symbol, position_qty, total_cost, total_executed_qty = row
                    
                    # Calculate average cost
                    avg_cost = None
                    if total_executed_qty and total_executed_qty > 0:
                        avg_cost = round(float(total_cost) / float(total_executed_qty), 2)
                    
                    # Get latest price
                    last_price = self._get_latest_price(symbol)
                    
                    # Calculate unrealized P&L
                    unrealized_pnl = 0.0
                    if position_qty != 0 and avg_cost and last_price:
                        if position_qty > 0:
                            # Long position
                            unrealized_pnl = round((last_price - avg_cost) * position_qty, 2)
                        else:
                            # Short position
                            unrealized_pnl = round((avg_cost - last_price) * abs(position_qty), 2)
                    
                    positions.append({
                        "book_id": pos_book_id,
                        "symbol": symbol,
                        "position_qty": int(position_qty),
                        "avg_cost": avg_cost,
                        "last_price": last_price,
                        "realized_pnl": 0.0,  # Simplified for MVP - would need position history for accurate realized P&L
                        "unrealized_pnl": unrealized_pnl,
                    })
                
                return positions
                
        except Exception as e:
            logger.error(f"Failed to get positions: {e}", exc_info=True)
            raise Exception(f"Failed to get positions: {e}") from e
        finally:
            if conn:
                self._return_connection(conn)

    async def get_pnl(self, book_id: Optional[str] = None) -> dict:
        """
        Get P&L summary.

        Args:
            book_id: Optional book ID to filter by

        Returns:
            Dictionary with:
            - total_realized_pnl
            - total_unrealized_pnl
            - total_pnl
            - positions: list of positions (same as get_positions)
        """
        positions = await self.get_positions(book_id=book_id)

        total_realized_pnl = sum(p["realized_pnl"] for p in positions)
        total_unrealized_pnl = sum(p["unrealized_pnl"] for p in positions)
        total_pnl = total_realized_pnl + total_unrealized_pnl

        return {
            "total_realized_pnl": round(total_realized_pnl, 2),
            "total_unrealized_pnl": round(total_unrealized_pnl, 2),
            "total_pnl": round(total_pnl, 2),
            "positions": positions,
        }

