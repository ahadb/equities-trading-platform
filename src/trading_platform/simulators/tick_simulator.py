"""Market Tick Simulator - Generates market price ticks"""

import asyncio
from datetime import datetime
from typing import List, Optional

import numpy as np

from ..bus.event_bus import EventBus
from ..events.event import EventType
from ..events.market_events import TickEvent
from ..logging_config import get_logger

logger = get_logger(__name__)


class TickSimulator:
    """
    Market Tick Simulator.
    
    Generates market price ticks using random walk and publishes TickEvent.
    """

    def __init__(
        self,
        event_bus: EventBus,
        symbols: List[str],
        initial_prices: Optional[dict[str, float]] = None,
        tick_interval: float = 1.0,
        volatility: float = 0.02,
    ):
        """
        Initialize Tick Simulator.

        Args:
            event_bus: Event bus for publishing tick events
            symbols: List of symbols to generate ticks for
            initial_prices: Optional dict of {symbol: initial_price}. If None, uses default prices.
            tick_interval: Seconds between ticks (default: 1.0)
            volatility: Price volatility factor for random walk (default: 0.02 = 2%)
        """
        self.event_bus = event_bus
        self.symbols = symbols
        self.tick_interval = tick_interval
        self.volatility = volatility
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # Initialize prices
        default_prices = {
            "AAPL": 150.0,
            "MSFT": 350.0,
            "GOOGL": 140.0,
            "TSLA": 250.0,
            "NVDA": 500.0,
        }
        self.prices = initial_prices or {}
        for symbol in symbols:
            if symbol not in self.prices:
                self.prices[symbol] = default_prices.get(symbol, 100.0)

        logger.info(
            f"TickSimulator initialized for {len(symbols)} symbols: {symbols}"
        )

    async def _generate_tick(self, symbol: str) -> TickEvent:
        """
        Generate a single tick for a symbol using random walk.

        Args:
            symbol: Symbol to generate tick for

        Returns:
            TickEvent with updated price
        """
        current_price = self.prices[symbol]

        # Random walk: price change = current_price * volatility * random_normal
        # This creates realistic price movements
        price_change = current_price * self.volatility * np.random.normal(0, 1)
        new_price = max(0.01, current_price + price_change)  # Ensure price > 0

        # Update stored price
        self.prices[symbol] = new_price

        # Create tick event
        tick = TickEvent(
            symbol=symbol,
            price=round(new_price, 2),  # Round to 2 decimal places
            ts=datetime.utcnow(),
        )

        return tick

    async def _run_simulation(self) -> None:
        """Main simulation loop."""
        logger.info("TickSimulator started")
        while self._running:
            try:
                # Generate ticks for all symbols
                for symbol in self.symbols:
                    tick = await self._generate_tick(symbol)
                    await self.event_bus.publish(tick)
                    logger.debug(f"Published tick: {symbol} @ ${tick.price}")

                # Wait for next tick interval
                await asyncio.sleep(self.tick_interval)

            except Exception as e:
                logger.error(f"Error in tick simulation: {e}", exc_info=True)
                await asyncio.sleep(self.tick_interval)  # Continue despite errors

        logger.info("TickSimulator stopped")

    async def start(self) -> None:
        """Start the tick simulator."""
        if self._running:
            logger.warning("TickSimulator is already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._run_simulation())
        logger.info("TickSimulator started")

    async def stop(self) -> None:
        """Stop the tick simulator."""
        if not self._running:
            return

        self._running = False
        if self._task:
            await self._task
        logger.info("TickSimulator stopped")

    def get_current_price(self, symbol: str) -> Optional[float]:
        """
        Get current simulated price for a symbol.

        Args:
            symbol: Symbol to get price for

        Returns:
            Current price or None if symbol not tracked
        """
        return self.prices.get(symbol)

