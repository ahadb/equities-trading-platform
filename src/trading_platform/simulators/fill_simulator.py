"""Fill/Execution Simulator

Simulates trade fills by listening to TradeCreated events and generating
ExecutionCreated events with realistic delays and prices.
Also persists executions to database.

Note: Trade status updates are handled by TradeBookingService when it receives
ExecutionCreated events.
"""

import asyncio
import random
from datetime import datetime
from typing import Dict, Optional
from uuid import UUID, uuid4

import psycopg2

from ..bus.event_bus import EventBus
from ..db.connection import get_db_connection, return_db_connection
from ..events.event import BaseEvent, EventType
from ..events.execution_events import ExecutionCreated
from ..events.market_events import TickEvent
from ..events.trade_events import TradeCreated
from ..logging_config import get_logger

logger = get_logger(__name__)


class FillSimulator:
    """
    Simulates trade fills/executions.

    Subscribes to TradeCreated events and generates ExecutionCreated events
    with realistic delays and prices based on market data.
    """

    def __init__(
        self,
        event_bus: EventBus,
        fill_delay_min: float = 0.5,
        fill_delay_max: float = 3.0,
        partial_fill_probability: float = 0.3,
        fill_spread_bps: int = 5,
    ):
        """
        Initialize the Fill Simulator.

        Args:
            event_bus: Event bus to subscribe to and publish events
            fill_delay_min: Minimum delay before fill (seconds)
            fill_delay_max: Maximum delay before fill (seconds)
            fill_spread_bps: Spread from market price in basis points (default 5bps)
            partial_fill_probability: Probability of partial fill (0.0-1.0)
        """
        self.event_bus = event_bus
        self.fill_delay_min = fill_delay_min
        self.fill_delay_max = fill_delay_max
        self.partial_fill_probability = partial_fill_probability
        self.fill_spread_bps = fill_spread_bps

        # Track latest market prices per symbol
        self._latest_prices: Dict[str, float] = {}

        # Track pending fills
        self._pending_fills: Dict[UUID, TradeCreated] = {}

        # Running state
        self._running = False
        self._subscription_id: Optional[str] = None
        self._tick_subscription_id: Optional[str] = None

    async def start(self) -> None:
        """Start the fill simulator."""
        if self._running:
            logger.warning("FillSimulator already running")
            return

        self._running = True

        # Subscribe to TradeCreated events
        self._subscription_id = self.event_bus.subscribe(
            EventType.TRADE_CREATED, self._handle_trade_created
        )

        # Subscribe to TickEvent to track market prices
        self._tick_subscription_id = self.event_bus.subscribe(
            EventType.TICK, self._handle_tick
        )

        logger.info("FillSimulator started")

    async def stop(self) -> None:
        """Stop the fill simulator."""
        if not self._running:
            return

        self._running = False

        # Unsubscribe from events
        if self._subscription_id:
            self.event_bus.unsubscribe(self._subscription_id)
        if self._tick_subscription_id:
            self.event_bus.unsubscribe(self._tick_subscription_id)

        logger.info("FillSimulator stopped")

    def _handle_tick(self, event: BaseEvent) -> None:
        """Handle TickEvent to track latest market prices."""
        if not isinstance(event, TickEvent):
            return

        self._latest_prices[event.symbol] = event.price
        logger.debug(f"Updated market price for {event.symbol}: ${event.price}")

    async def _handle_trade_created(self, event: BaseEvent) -> None:
        """Handle TradeCreated event and schedule a fill."""
        if not isinstance(event, TradeCreated):
            return

        logger.info(
            f"📥 FillSimulator received TradeCreated: trade_id={event.trade_id}, "
            f"symbol={event.symbol}, qty={event.qty}, side={event.side}, book_id={event.book_id}"
        )

        # Store pending fill
        self._pending_fills[event.trade_id] = event

        # Schedule fill with random delay
        asyncio.create_task(self._simulate_fill(event))

    async def _simulate_fill(self, trade: TradeCreated) -> None:
        """Simulate a fill for a trade with delay and realistic price."""
        # Random delay before fill
        delay = random.uniform(self.fill_delay_min, self.fill_delay_max)
        logger.debug(f"FillSimulator: Scheduling fill for trade {trade.trade_id} in {delay:.2f}s")
        await asyncio.sleep(delay)

        # Check if still pending (trade might have been cancelled)
        if trade.trade_id not in self._pending_fills:
            logger.debug(f"Trade {trade.trade_id} no longer pending, skipping fill")
            return
        
        logger.info(f"🔄 FillSimulator: Generating fill for trade {trade.trade_id}")

        # Get market price or use limit price as fallback
        market_price = self._latest_prices.get(trade.symbol)
        if market_price is None:
            # No market data, use limit price if available
            if trade.limit_price:
                fill_price = trade.limit_price
                logger.warning(
                    f"No market price for {trade.symbol}, using limit price: ${fill_price}"
                )
            else:
                # Generate a reasonable price (this shouldn't happen in production)
                fill_price = 100.0
                logger.warning(
                    f"No market or limit price for {trade.symbol}, using default: ${fill_price}"
                )
        else:
            # Apply spread based on side
            spread = market_price * (self.fill_spread_bps / 10000)
            if trade.side == "BUY":
                # Buy at slightly above market (paying the spread)
                fill_price = market_price + spread
            else:  # SELL
                # Sell at slightly below market (paying the spread)
                fill_price = market_price - spread

        # Round to 2 decimal places
        fill_price = round(fill_price, 2)

        # Determine fill quantity (partial or full)
        if random.random() < self.partial_fill_probability and trade.qty > 1:
            # Partial fill (50-90% of quantity)
            fill_qty = random.randint(
                max(1, trade.qty // 2), max(1, int(trade.qty * 0.9))
            )
        else:
            # Full fill
            fill_qty = trade.qty

        # Create execution event
        execution = ExecutionCreated(
            exec_id=uuid4(),
            trade_id=trade.trade_id,
            symbol=trade.symbol,
            qty=fill_qty,
            price=fill_price,
            ts=datetime.utcnow(),
        )

        # Persist execution to database
        await self._persist_execution(execution, trade.book_id, trade.side)

        # Publish execution event
        await self.event_bus.publish(execution)
        logger.info(
            f"Generated fill: trade_id={trade.trade_id}, "
            f"exec_id={execution.exec_id}, qty={fill_qty}/{trade.qty}, "
            f"price=${fill_price}"
        )

        # Remove from pending fills
        self._pending_fills.pop(trade.trade_id, None)

    async def _persist_execution(
        self, execution: ExecutionCreated, book_id: str, side: str
    ) -> None:
        """Persist execution to database."""
        conn = None
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                # Insert execution
                cur.execute("""
                    INSERT INTO executions (
                        exec_id, trade_id, book_id, symbol, side, qty, price, ts
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s
                    )
                """, (
                    str(execution.exec_id),
                    str(execution.trade_id),
                    book_id,
                    execution.symbol,
                    side,
                    execution.qty,
                    execution.price,
                    execution.ts,
                ))
            
            conn.commit()
            logger.info(
                f"Persisted execution {execution.exec_id} to database: "
                f"trade_id={execution.trade_id}, symbol={execution.symbol}, "
                f"qty={execution.qty}, price=${execution.price}"
            )
        except psycopg2.errors.UndefinedTable as e:
            if conn:
                conn.rollback()
            logger.error(
                f"Executions table does not exist! Run migration: {e}. "
                f"Execution {execution.exec_id} will not be persisted."
            )
            raise  # Re-raise so we know the table is missing
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(
                f"Failed to persist execution {execution.exec_id}: {e}",
                exc_info=True
            )
            # Don't fail the fill - execution event is still published
        finally:
            if conn:
                return_db_connection(conn)

