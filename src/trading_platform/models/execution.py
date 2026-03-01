"""Execution domain model"""

from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Execution(BaseModel):
    """Execution model representing a fill"""

    exec_id: UUID = Field(default_factory=uuid4, description="Unique execution identifier")
    trade_id: UUID = Field(..., description="Associated trade identifier")
    symbol: str = Field(..., description="Security symbol")
    qty: int = Field(..., gt=0, description="Execution quantity")
    price: float = Field(..., gt=0, description="Execution price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Timestamp")

    class Config:
        json_encoders = {UUID: str, datetime: lambda v: v.isoformat()}

