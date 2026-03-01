"""Execution lifecycle events"""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from .event import BaseEvent, EventType


class ExecutionCreated(BaseEvent):
    """Event emitted when an execution (fill) occurs"""

    type: EventType = Field(default=EventType.EXECUTION_CREATED, description="Event type")
    exec_id: UUID = Field(..., description="Execution identifier")
    trade_id: UUID = Field(..., description="Associated trade identifier")
    symbol: str = Field(..., description="Security symbol")
    qty: int = Field(..., gt=0, description="Execution quantity")
    price: float = Field(..., gt=0, description="Execution price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

