"""Market data events"""

from datetime import datetime

from pydantic import Field

from .event import BaseEvent, EventType


class TickEvent(BaseEvent):
    """Event emitted when a market tick occurs"""

    type: EventType = Field(default=EventType.TICK, description="Event type")
    symbol: str = Field(..., description="Security symbol")
    price: float = Field(..., gt=0, description="Current market price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

