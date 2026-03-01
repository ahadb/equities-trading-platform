"""Trade Booking Service - Authoritative source for trades"""

from typing import List, Optional
from uuid import UUID

import psycopg2
from psycopg2.extensions import connection

from ..db.connection import get_db_connection, return_db_connection
from ..events.event import BaseEvent, EventType
from ..events.execution_events import ExecutionCreated
from ..events.trade_events import TradeCreated, TradeUpdated, TradeCancelled
from ..interfaces.event_bus import EventBus
from ..interfaces.services import TradeBookingService as ITradeBookingService
from ..logging_config import get_logger
from ..models.trade import Trade, TradeStatus
from .validation import validate_book_id, validate_symbol

logger = get_logger(__name__)


class TradeBookingService(ITradeBookingService):
    """
    Trade Booking Service implementation.
    
    Authoritative source for trades. Persists trades to database and publishes events.
    """

    def __init__(self, event_bus: EventBus, db_connection: Optional[connection] = None):
        """
        Initialize Trade Booking Service.

        Args:
            event_bus: Event bus for publishing trade lifecycle events
            db_connection: Optional database connection. If None, uses connection pool.
        """
        self.event_bus = event_bus
        self._db_connection = db_connection
        self._should_close_connection = db_connection is None
        
        # Subscription tracking for ExecutionCreated events
        self._subscription_id: Optional[str] = None
        self._started = False

    def _get_connection(self) -> connection:
        """Get database connection."""
        if self._db_connection:
            return self._db_connection
        return get_db_connection()

    def _return_connection(self, conn: connection) -> None:
        """Return database connection to pool if using pool."""
        if not self._db_connection:
            return_db_connection(conn)

    def _trade_to_dict(self, trade: Trade) -> dict:
        """Convert Trade model to dictionary for SQL insertion."""
        return {
            "trade_id": str(trade.trade_id),
            "client_trade_id": trade.client_trade_id,
            "book_id": trade.book_id,
            "symbol": trade.symbol,
            "side": trade.side.value if hasattr(trade.side, "value") else trade.side,
            "qty": trade.qty,
            "limit_price": trade.limit_price,
            "status": trade.status.value if hasattr(trade.status, "value") else trade.status,
            "ts": trade.ts,
            "counterparty_id": trade.counterparty_id,
            "borrow_qty": trade.borrow_qty,
            "borrow_rate_bps": trade.borrow_rate_bps,
            "locate_id": trade.locate_id,
        }

    def _row_to_trade(self, row: tuple) -> Trade:
        """Convert database row to Trade model."""
        return Trade(
            trade_id=UUID(row[0]),
            client_trade_id=row[1],
            book_id=row[2],
            symbol=row[3],
            side=row[4],
            qty=row[5],
            limit_price=row[6],
            status=row[7],
            ts=row[8],
            counterparty_id=row[9],
            borrow_qty=row[10],
            borrow_rate_bps=row[11],
            locate_id=row[12],
        )

    async def create_trade(self, trade: Trade) -> Trade:
        """
        Create a new trade.

        Validates trade, checks idempotency, persists to database, then publishes TradeCreated event.

        Args:
            trade: The trade to create

        Returns:
            The created trade with generated trade_id (or existing trade if client_trade_id matches)

        Raises:
            ValueError: If validation fails
            Exception: If trade creation fails
        """
        conn = self._get_connection()
        try:
            # Validation
            validate_book_id(trade.book_id, conn)
            validate_symbol(trade.symbol, conn)

            # Idempotency check: if client_trade_id provided, check if trade already exists
            if trade.client_trade_id:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT trade_id, client_trade_id, book_id, symbol, side, qty, limit_price, status, ts,
                               counterparty_id, borrow_qty, borrow_rate_bps, locate_id
                        FROM trades
                        WHERE client_trade_id = %s
                    """, (trade.client_trade_id,))
                    row = cur.fetchone()
                    if row:
                        existing_trade = self._row_to_trade(row)
                        logger.info(f"Trade with client_trade_id {trade.client_trade_id} already exists: {existing_trade.trade_id}")
                        return existing_trade

            with conn.cursor() as cur:
                # Insert trade
                cur.execute("""
                    INSERT INTO trades (
                        trade_id, client_trade_id, book_id, symbol, side, qty, limit_price, status, ts,
                        counterparty_id, borrow_qty, borrow_rate_bps, locate_id
                    ) VALUES (
                        %(trade_id)s, %(client_trade_id)s, %(book_id)s, %(symbol)s, %(side)s, %(qty)s, %(limit_price)s,
                        %(status)s, %(ts)s, %(counterparty_id)s, %(borrow_qty)s,
                        %(borrow_rate_bps)s, %(locate_id)s
                    )
                """, self._trade_to_dict(trade))

            # Commit transaction
            conn.commit()

            # Publish event after successful commit
            event = TradeCreated(
                trade_id=trade.trade_id,
                book_id=trade.book_id,
                symbol=trade.symbol,
                side=trade.side.value if hasattr(trade.side, "value") else trade.side,
                qty=trade.qty,
                limit_price=trade.limit_price,
                ts=trade.ts,
                counterparty_id=trade.counterparty_id,
                borrow_qty=trade.borrow_qty,
                borrow_rate_bps=trade.borrow_rate_bps,
                locate_id=trade.locate_id,
            )
            await self.event_bus.publish(event)

            logger.info(f"Created trade {trade.trade_id} for book {trade.book_id}")
            return trade

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create trade: {e}", exc_info=True)
            raise Exception(f"Failed to create trade: {e}") from e
        finally:
            self._return_connection(conn)

    async def update_trade(self, trade_id: UUID, trade: Trade) -> Trade:
        """
        Update an existing trade.

        Updates trade in database, then publishes TradeUpdated event.

        Args:
            trade_id: The ID of the trade to update
            trade: The updated trade data

        Returns:
            The updated trade

        Raises:
            Exception: If trade not found or update fails
        """
        conn = self._get_connection()
        try:
            # First, get existing trade to verify it exists
            existing = await self.get_trade(trade_id)
            if not existing:
                raise Exception(f"Trade {trade_id} not found")

            # Ensure trade_id matches
            trade.trade_id = trade_id

            with conn.cursor() as cur:
                # Update trade
                trade_dict = self._trade_to_dict(trade)
                cur.execute("""
                    UPDATE trades SET
                        book_id = %(book_id)s,
                        symbol = %(symbol)s,
                        side = %(side)s,
                        qty = %(qty)s,
                        limit_price = %(limit_price)s,
                        status = %(status)s,
                        counterparty_id = %(counterparty_id)s,
                        borrow_qty = %(borrow_qty)s,
                        borrow_rate_bps = %(borrow_rate_bps)s,
                        locate_id = %(locate_id)s
                    WHERE trade_id = %(trade_id)s
                """, trade_dict)

            # Commit transaction
            conn.commit()

            # Publish event after successful commit
            event = TradeUpdated(
                trade_id=trade.trade_id,
                book_id=trade.book_id,
                symbol=trade.symbol,
                side=trade.side.value if hasattr(trade.side, "value") else trade.side,
                qty=trade.qty,
                limit_price=trade.limit_price,
                ts=trade.ts,
                counterparty_id=trade.counterparty_id,
                borrow_qty=trade.borrow_qty,
                borrow_rate_bps=trade.borrow_rate_bps,
                locate_id=trade.locate_id,
            )
            await self.event_bus.publish(event)

            logger.info(f"Updated trade {trade_id}")
            return trade

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update trade {trade_id}: {e}", exc_info=True)
            raise Exception(f"Failed to update trade {trade_id}: {e}") from e
        finally:
            self._return_connection(conn)

    async def cancel_trade(self, trade_id: UUID) -> Trade:
        """
        Cancel a trade.

        Updates trade status to CANCELLED, then publishes TradeCancelled event.

        Args:
            trade_id: The ID of the trade to cancel

        Returns:
            The cancelled trade

        Raises:
            Exception: If trade not found or cancellation fails
        """
        conn = self._get_connection()
        try:
            # Get existing trade
            trade = await self.get_trade(trade_id)
            if not trade:
                raise Exception(f"Trade {trade_id} not found")

            # Check if already cancelled
            if trade.status == TradeStatus.CANCELLED:
                logger.warning(f"Trade {trade_id} is already cancelled")
                return trade

            with conn.cursor() as cur:
                # Update status to CANCELLED
                cur.execute("""
                    UPDATE trades SET status = %s
                    WHERE trade_id = %s
                """, (TradeStatus.CANCELLED.value, str(trade_id)))

            # Commit transaction
            conn.commit()

            # Update trade object
            trade.status = TradeStatus.CANCELLED

            # Publish event after successful commit
            event = TradeCancelled(
                trade_id=trade.trade_id,
                book_id=trade.book_id,
                symbol=trade.symbol,
                ts=trade.ts,
            )
            await self.event_bus.publish(event)

            logger.info(f"Cancelled trade {trade_id}")
            return trade

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to cancel trade {trade_id}: {e}", exc_info=True)
            raise Exception(f"Failed to cancel trade {trade_id}: {e}") from e
        finally:
            self._return_connection(conn)

    async def get_trades(
        self, book_id: Optional[str] = None
    ) -> List[Trade]:
        """
        Get trades, optionally filtered by book_id.

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of trades
        """
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                if book_id:
                    cur.execute("""
                        SELECT trade_id, client_trade_id, book_id, symbol, side, qty, limit_price, status, ts,
                               counterparty_id, borrow_qty, borrow_rate_bps, locate_id
                        FROM trades
                        WHERE book_id = %s
                        ORDER BY created_at DESC
                    """, (book_id,))
                else:
                    cur.execute("""
                        SELECT trade_id, client_trade_id, book_id, symbol, side, qty, limit_price, status, ts,
                               counterparty_id, borrow_qty, borrow_rate_bps, locate_id
                        FROM trades
                        ORDER BY created_at DESC
                    """)

                rows = cur.fetchall()
                return [self._row_to_trade(row) for row in rows]

        except Exception as e:
            logger.error(f"Failed to get trades: {e}", exc_info=True)
            raise Exception(f"Failed to get trades: {e}") from e
        finally:
            self._return_connection(conn)

    async def get_trade(self, trade_id: UUID) -> Optional[Trade]:
        """
        Get a single trade by ID.

        Args:
            trade_id: The trade ID

        Returns:
            The trade if found, None otherwise
        """
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT trade_id, client_trade_id, book_id, symbol, side, qty, limit_price, status, ts,
                           counterparty_id, borrow_qty, borrow_rate_bps, locate_id
                    FROM trades
                    WHERE trade_id = %s
                """, (str(trade_id),))

                row = cur.fetchone()
                if row:
                    return self._row_to_trade(row)
                return None

        except Exception as e:
            logger.error(f"Failed to get trade {trade_id}: {e}", exc_info=True)
            raise Exception(f"Failed to get trade {trade_id}: {e}") from e
        finally:
            self._return_connection(conn)

    async def start(self) -> None:
        """Start the trade booking service and subscribe to execution events."""
        if self._started:
            logger.warning("TradeBookingService already started")
            return

        # Subscribe to ExecutionCreated events to update trade status
        self._subscription_id = self.event_bus.subscribe(
            EventType.EXECUTION_CREATED, self._handle_execution_created
        )

        self._started = True
        logger.info("TradeBookingService started (subscribed to ExecutionCreated events)")

    async def stop(self) -> None:
        """Stop the trade booking service and unsubscribe from events."""
        if not self._started:
            return

        if self._subscription_id:
            self.event_bus.unsubscribe(self._subscription_id)
            self._subscription_id = None

        self._started = False
        logger.info("TradeBookingService stopped")

    async def _handle_execution_created(self, event: BaseEvent) -> None:
        """Handle ExecutionCreated event and update trade status."""
        if not isinstance(event, ExecutionCreated):
            return

        await self._update_trade_status_from_executions(event.trade_id)

    async def _update_trade_status_from_executions(self, trade_id: UUID) -> None:
        """
        Update trade status based on total filled quantity from executions.
        
        Status logic:
        - FILLED: total_filled >= trade_qty
        - PARTIALLY_FILLED: total_filled > 0 but < trade_qty
        - PENDING: total_filled = 0
        """
        conn = None
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                # Calculate total filled quantity for this trade
                cur.execute("""
                    SELECT COALESCE(SUM(qty), 0) 
                    FROM executions 
                    WHERE trade_id = %s
                """, (str(trade_id),))
                total_filled_qty = cur.fetchone()[0]

                # Get trade quantity
                cur.execute("""
                    SELECT qty, status 
                    FROM trades 
                    WHERE trade_id = %s
                """, (str(trade_id),))
                trade_row = cur.fetchone()
                
                if not trade_row:
                    logger.warning(
                        f"Trade {trade_id} not found when updating status from executions"
                    )
                    return

                trade_qty, current_status = trade_row

                # Determine new status
                if total_filled_qty >= trade_qty:
                    new_status = "FILLED"
                elif total_filled_qty > 0:
                    new_status = "PARTIALLY_FILLED"
                else:
                    new_status = "PENDING"

                # Only update if status changed
                if new_status != current_status:
                    cur.execute("""
                        UPDATE trades 
                        SET status = %s 
                        WHERE trade_id = %s
                    """, (new_status, str(trade_id)))

                    conn.commit()
                    logger.info(
                        f"Updated trade {trade_id} status: {current_status} -> {new_status} "
                        f"(filled: {total_filled_qty}/{trade_qty})"
                    )
                else:
                    logger.debug(
                        f"Trade {trade_id} status unchanged: {current_status} "
                        f"(filled: {total_filled_qty}/{trade_qty})"
                    )

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(
                f"Failed to update trade status for {trade_id}: {e}",
                exc_info=True
            )
        finally:
            if conn:
                self._return_connection(conn)

