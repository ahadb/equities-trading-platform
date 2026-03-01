"""Position and P&L API endpoints"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException

from ..services.position_pnl import PositionPnlService


def create_position_pnl_router(position_pnl_service: PositionPnlService) -> APIRouter:
    """
    Create position/P&L router with service dependency.

    Args:
        position_pnl_service: Position/P&L service instance

    Returns:
        Configured FastAPI router
    """
    router = APIRouter(prefix="/positions", tags=["positions"])

    @router.get("", response_model=List[dict])
    async def get_positions(book_id: Optional[str] = None):
        """
        Get positions per (book, symbol).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of position entries with:
            - book_id, symbol
            - position_qty (positive for long, negative for short)
            - avg_cost, last_price
            - realized_pnl, unrealized_pnl
        """
        try:
            return await position_pnl_service.get_positions(book_id=book_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error getting positions: {str(e)}")

    @router.get("/pnl", response_model=dict)
    async def get_pnl(book_id: Optional[str] = None):
        """
        Get P&L summary.

        Args:
            book_id: Optional book ID to filter by

        Returns:
            Dictionary with:
            - total_realized_pnl
            - total_unrealized_pnl
            - total_pnl
            - positions: list of positions
        """
        try:
            return await position_pnl_service.get_pnl(book_id=book_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error getting P&L: {str(e)}")

    return router

