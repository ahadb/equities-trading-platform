"""API request/response schemas"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from ..models.trade import TradeSide


class TradeCreateRequest(BaseModel):
    """Request schema for creating a trade"""

    client_trade_id: Optional[str] = Field(None, description="Client-provided idempotency key")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol")
    side: TradeSide = Field(..., description="Trade side (BUY or SELL)")
    qty: int = Field(..., gt=0, description="Total quantity")
    limit_price: Optional[float] = Field(None, gt=0, description="Limit price (optional)")
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, ge=0, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, ge=0, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")


class TradeUpdateRequest(BaseModel):
    """Request schema for updating a trade"""

    book_id: Optional[str] = Field(None, description="Trading book identifier")
    symbol: Optional[str] = Field(None, description="Security symbol")
    side: Optional[TradeSide] = Field(None, description="Trade side (BUY or SELL)")
    qty: Optional[int] = Field(None, gt=0, description="Total quantity")
    limit_price: Optional[float] = Field(None, gt=0, description="Limit price")
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, ge=0, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, ge=0, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")


class TradeResponse(BaseModel):
    """Response schema for trade"""

    trade_id: UUID = Field(..., description="Trade identifier")
    client_trade_id: Optional[str] = Field(None, description="Client-provided idempotency key")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol")
    side: str = Field(..., description="Trade side")
    qty: int = Field(..., description="Total quantity")
    limit_price: Optional[float] = Field(None, description="Limit price")
    status: str = Field(..., description="Trade status")
    ts: datetime = Field(..., description="Timestamp")
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")

    @classmethod
    def from_trade(cls, trade) -> "TradeResponse":
        """Create TradeResponse from Trade model."""
        return cls(
            trade_id=trade.trade_id,
            client_trade_id=trade.client_trade_id,
            book_id=trade.book_id,
            symbol=trade.symbol,
            side=trade.side.value if hasattr(trade.side, "value") else trade.side,
            qty=trade.qty,
            limit_price=trade.limit_price,
            status=trade.status.value if hasattr(trade.status, "value") else trade.status,
            ts=trade.ts,
            counterparty_id=trade.counterparty_id,
            borrow_qty=trade.borrow_qty,
            borrow_rate_bps=trade.borrow_rate_bps,
            locate_id=trade.locate_id,
        )


class ErrorResponse(BaseModel):
    """Error response schema"""

    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Error detail")

