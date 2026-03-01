"""FastAPI endpoints for Trade Booking Service"""

from typing import Optional
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from ..bus.event_bus import InMemoryEventBus
from ..db.connection import get_db_connection, return_db_connection
from ..models.trade import Trade, TradeStatus
from ..services.blotter import BlotterService
from ..services.position_pnl import PositionPnlService
from ..services.trade_booking import TradeBookingService
from .blotter_api import create_blotter_router
from .position_pnl_api import create_position_pnl_router
from .schemas import (
    ErrorResponse,
    TradeCreateRequest,
    TradeResponse,
    TradeUpdateRequest,
)


def create_app(event_bus: Optional[InMemoryEventBus] = None) -> FastAPI:
    """
    Create FastAPI application with trade booking endpoints.

    Args:
        event_bus: Optional event bus. If None, creates a new InMemoryEventBus.

    Returns:
        FastAPI application instance
    """
    if event_bus is None:
        event_bus = InMemoryEventBus()

    # Initialize services
    trade_service = TradeBookingService(event_bus=event_bus)
    blotter_service = BlotterService(event_bus=event_bus)
    position_pnl_service = PositionPnlService(event_bus=event_bus)

    app = FastAPI(
        title="Trading Platform API",
        description="Event-Driven Domestic Equities Trading Platform",
        version="0.1.0",
    )

    # Store services in app state for access in main.py
    app.state.trade_service = trade_service
    app.state.blotter_service = blotter_service
    app.state.position_pnl_service = position_pnl_service

    # Include routers
    app.include_router(create_blotter_router(blotter_service))
    app.include_router(create_position_pnl_router(position_pnl_service))

    @app.get("/health")
    async def health_check():
        """
        Health check endpoint.
        
        Checks database connectivity and returns service status.
        """
        try:
            # Check database connectivity
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
                return {
                    "status": "healthy",
                    "database": "connected",
                    "event_bus": "connected",
                }
            finally:
                return_db_connection(conn)
        except Exception as e:
            return {
                "status": "unhealthy",
                "database": "disconnected",
                "event_bus": "unknown",
                "error": str(e),
            }, 503

    @app.post("/trades", response_model=TradeResponse, status_code=201)
    async def create_trade(request: TradeCreateRequest) -> TradeResponse:
        """
        Create a new trade.

        Creates trade in database and publishes TradeCreated event.
        """
        try:
            trade = Trade(
                client_trade_id=request.client_trade_id,
                book_id=request.book_id,
                symbol=request.symbol,
                side=request.side,
                qty=request.qty,
                limit_price=request.limit_price,
                status=TradeStatus.PENDING,
                counterparty_id=request.counterparty_id,
                borrow_qty=request.borrow_qty,
                borrow_rate_bps=request.borrow_rate_bps,
                locate_id=request.locate_id,
            )
            created_trade = await trade_service.create_trade(trade)
            return TradeResponse.from_trade(created_trade)
        except ValueError as e:
            # Validation errors
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/trades", response_model=list[TradeResponse])
    async def list_trades(
        book_id: Optional[str] = Query(None, description="Filter by book ID")
    ) -> list[TradeResponse]:
        """
        List trades, optionally filtered by book_id.
        """
        try:
            trades = await trade_service.get_trades(book_id=book_id)
            return [TradeResponse.from_trade(trade) for trade in trades]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/trades/{trade_id}", response_model=TradeResponse)
    async def get_trade(trade_id: UUID) -> TradeResponse:
        """
        Get a single trade by ID.
        """
        try:
            trade = await trade_service.get_trade(trade_id)
            if not trade:
                raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")
            return TradeResponse.from_trade(trade)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.put("/trades/{trade_id}", response_model=TradeResponse)
    async def update_trade(
        trade_id: UUID, request: TradeUpdateRequest
    ) -> TradeResponse:
        """
        Update an existing trade.

        Updates trade in database and publishes TradeUpdated event.
        """
        try:
            # Get existing trade
            existing_trade = await trade_service.get_trade(trade_id)
            if not existing_trade:
                raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")

            # Update fields that are provided
            update_dict = request.model_dump(exclude_unset=True)
            for key, value in update_dict.items():
                setattr(existing_trade, key, value)

            updated_trade = await trade_service.update_trade(trade_id, existing_trade)
            return TradeResponse.from_trade(updated_trade)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.delete("/trades/{trade_id}", response_model=TradeResponse)
    async def cancel_trade(trade_id: UUID) -> TradeResponse:
        """
        Cancel a trade.

        Updates trade status to CANCELLED and publishes TradeCancelled event.
        """
        try:
            cancelled_trade = await trade_service.cancel_trade(trade_id)
            return TradeResponse.from_trade(cancelled_trade)
        except Exception as e:
            error_msg = str(e)
            if "not found" in error_msg.lower():
                raise HTTPException(status_code=404, detail=error_msg)
            raise HTTPException(status_code=400, detail=error_msg)

    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        """Global exception handler."""
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(error="Internal server error", detail=str(exc)).model_dump(),
        )

    return app

