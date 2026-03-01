"""Trade domain model"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class TradeSide(str, Enum):
    """Trade side (BUY or SELL)"""

    BUY = "BUY"
    SELL = "SELL"


class TradeStatus(str, Enum):
    """Trade status"""

    PENDING = "PENDING"
    BOOKED = "BOOKED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"


class Trade(BaseModel):
    """Trade model representing an order/trade"""

    trade_id: UUID = Field(default_factory=uuid4, description="Unique trade identifier")
    client_trade_id: Optional[str] = Field(None, description="Client-provided idempotency key")
    book_id: str = Field(..., description="Trading book identifier")
    symbol: str = Field(..., description="Security symbol (e.g., 'AAPL')")
    side: TradeSide = Field(..., description="Trade side (BUY or SELL)")
    qty: int = Field(..., gt=0, description="Total quantity")
    limit_price: Optional[float] = Field(None, gt=0, description="Limit price (optional)")
    status: TradeStatus = Field(
        default=TradeStatus.PENDING, description="Trade status"
    )
    ts: datetime = Field(default_factory=datetime.utcnow, description="Timestamp")

    # Prime/borrow metadata (optional)
    counterparty_id: Optional[str] = Field(None, description="Counterparty identifier")
    borrow_qty: Optional[int] = Field(None, ge=0, description="Borrow quantity")
    borrow_rate_bps: Optional[int] = Field(None, ge=0, description="Borrow rate in basis points")
    locate_id: Optional[str] = Field(None, description="Locate identifier")

    class Config:
        use_enum_values = True
        json_encoders = {UUID: str, datetime: lambda v: v.isoformat()}

