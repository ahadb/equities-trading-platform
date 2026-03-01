"""Base event class and event types"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Event type enumeration"""

    # Trade lifecycle events
    TRADE_CREATED = "TRADE_CREATED"
    TRADE_UPDATED = "TRADE_UPDATED"
    TRADE_CANCELLED = "TRADE_CANCELLED"

    # Execution events
    EXECUTION_CREATED = "EXECUTION_CREATED"

    # Market data events
    TICK = "TICK"


class BaseEvent(BaseModel):
    """Base event class"""

    type: EventType = Field(..., description="Event type")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    class Config:
        use_enum_values = True
        json_encoders = {datetime: lambda v: v.isoformat()}

