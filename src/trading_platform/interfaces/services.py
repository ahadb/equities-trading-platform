"""Service interfaces"""

from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from ..models.execution import Execution
from ..models.trade import Trade


class TradeBookingService(ABC):
    """Interface for trade booking service"""

    @abstractmethod
    async def create_trade(self, trade: Trade) -> Trade:
        """
        Create a new trade.

        Args:
            trade: The trade to create

        Returns:
            The created trade with generated trade_id
        """
        pass

    @abstractmethod
    async def update_trade(self, trade_id: UUID, trade: Trade) -> Trade:
        """
        Update an existing trade.

        Args:
            trade_id: The ID of the trade to update
            trade: The updated trade data

        Returns:
            The updated trade
        """
        pass

    @abstractmethod
    async def cancel_trade(self, trade_id: UUID) -> Trade:
        """
        Cancel a trade.

        Args:
            trade_id: The ID of the trade to cancel

        Returns:
            The cancelled trade
        """
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    async def get_trade(self, trade_id: UUID) -> Optional[Trade]:
        """
        Get a single trade by ID.

        Args:
            trade_id: The trade ID

        Returns:
            The trade if found, None otherwise
        """
        pass


class BlotterService(ABC):
    """Interface for blotter service (derived state projection)"""

    @abstractmethod
    async def get_blotter(
        self, book_id: Optional[str] = None
    ) -> List[dict]:
        """
        Get blotter view (orders/trades summary with aggregated filled_qty, status).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of blotter entries with:
            - trade_id, book_id, symbol, side, qty, limit_price
            - filled_qty (aggregated from executions)
            - avg_fill_price (weighted average)
            - status (PENDING, PARTIALLY_FILLED, FILLED, CANCELLED)
        """
        pass

    @abstractmethod
    async def get_executions(
        self, book_id: Optional[str] = None
    ) -> List[Execution]:
        """
        Get executions list (raw fills).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of executions
        """
        pass


class PositionPnlService(ABC):
    """Interface for position and P&L service (derived state projection)"""

    @abstractmethod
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
            - realized_pnl
            - unrealized_pnl
        """
        pass

    @abstractmethod
    async def get_pnl(
        self, book_id: Optional[str] = None
    ) -> dict:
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
        pass

