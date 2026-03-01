"""Trade lifecycle events"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from .event import BaseEvent, EventType


class TradeCreated(BaseEvent):
    """Event emitted when a trade is created"""

    type: EventType = Field(default=EventType.TRADE_CREATED, description="Event type")
    trade_id: UUID = Field(..., description="Trade identifier")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol")
    side: str = Field(..., description="Trade side (BUY or SELL)")
    qty: int = Field(..., gt=0, description="Total quantity")
    limit_price: Optional[float] = Field(None, gt=0, description="Limit price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

    # Prime/borrow metadata (optional)
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, ge=0, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, ge=0, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")


class TradeUpdated(BaseEvent):
    """Event emitted when a trade is updated"""

    type: EventType = Field(default=EventType.TRADE_UPDATED, description="Event type")
    trade_id: UUID = Field(..., description="Trade identifier")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol")
    side: str = Field(..., description="Trade side (BUY or SELL)")
    qty: int = Field(..., gt=0, description="Total quantity")
    limit_price: Optional[float] = Field(None, gt=0, description="Limit price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

    # Prime/borrow metadata (optional)
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, ge=0, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, ge=0, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")


class TradeCancelled(BaseEvent):
    """Event emitted when a trade is cancelled"""

    type: EventType = Field(default=EventType.TRADE_CANCELLED, description="Event type")
    trade_id: UUID = Field(..., description="Trade identifier")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

