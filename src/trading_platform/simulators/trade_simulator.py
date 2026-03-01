"""Trade Simulator - Generates trades automatically for testing/demo"""

import asyncio
import random
from typing import List, Optional

from ..logging_config import get_logger
from ..models.trade import Trade, TradeSide, TradeStatus
from ..services.trade_booking import TradeBookingService

logger = get_logger(__name__)


class TradeSimulator:
    """
    Trade Simulator - Automatically generates trades for testing/demo.
    
    Creates trades periodically and publishes TradeCreated events,
    which triggers the Fill Simulator and eventually Position/P&L updates.
    """

    def __init__(
        self,
        trade_service: TradeBookingService,
        book_ids: List[str] = None,
        symbols: List[str] = None,
        trade_interval: float = 2.5,
        min_qty: int = 10,
        max_qty: int = 500,
    ):
        """
        Initialize Trade Simulator.

        Args:
            trade_service: Trade Booking Service to create trades (persists to DB and publishes events)
            book_ids: List of book IDs to use (default: ["BOOK1"])
            symbols: List of symbols to trade (default: common stocks)
            trade_interval: Seconds between trades (default: 2.5)
            min_qty: Minimum trade quantity (default: 10)
            max_qty: Maximum trade quantity (default: 500)
        """
        self.trade_service = trade_service
        self.book_ids = book_ids or ["BOOK1"]
        self.symbols = symbols or ["AAPL", "MSFT", "GOOGL", "TSLA", "NVDA"]
        self.trade_interval = trade_interval
        self.min_qty = min_qty
        self.max_qty = max_qty

        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the trade simulator."""
        if self._running:
            logger.warning("TradeSimulator already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._run_simulation())
        logger.info("TradeSimulator started")

    async def stop(self) -> None:
        """Stop the trade simulator."""
        if not self._running:
            return

        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("TradeSimulator stopped")

    async def _run_simulation(self) -> None:
        """Main simulation loop - generates trades periodically."""
        logger.info("TradeSimulator started generating trades")
        
        while self._running:
            try:
                # Generate a random trade
                trade = await self._generate_trade()
                
                # Create trade via Trade Booking Service
                # This persists to DB and publishes TradeCreated event
                created_trade = await self.trade_service.create_trade(trade)
                logger.info(
                    f"Generated trade: {created_trade.symbol} {created_trade.side} {created_trade.qty} @ "
                    f"${created_trade.limit_price or 'MARKET'} (book: {created_trade.book_id}, "
                    f"trade_id: {created_trade.trade_id})"
                )

                # Wait for next trade interval
                await asyncio.sleep(self.trade_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in TradeSimulator: {e}", exc_info=True)
                await asyncio.sleep(self.trade_interval)

    async def _generate_trade(self) -> Trade:
        """Generate a random trade."""
        # Random book
        book_id = random.choice(self.book_ids)
        
        # Random symbol
        symbol = random.choice(self.symbols)
        
        # Random side (BUY or SELL)
        side = TradeSide.BUY if random.random() < 0.5 else TradeSide.SELL
        
        # Random quantity
        qty = random.randint(self.min_qty, self.max_qty)
        
        # Random limit price (optional - 70% chance of having limit price)
        limit_price = None
        if random.random() < 0.7:
            # Generate a reasonable price based on symbol
            base_prices = {
                "AAPL": 150.0,
                "MSFT": 350.0,
                "GOOGL": 140.0,
                "TSLA": 250.0,
                "NVDA": 500.0,
            }
            base_price = base_prices.get(symbol, 100.0)
            # Random price within ±5% of base
            limit_price = round(
                base_price * random.uniform(0.95, 1.05), 2
            )

        # Create Trade model (will be persisted by Trade Booking Service)
        trade = Trade(
            book_id=book_id,
            symbol=symbol,
            side=side,
            qty=qty,
            limit_price=limit_price,
            status=TradeStatus.PENDING,
        )

        return trade

