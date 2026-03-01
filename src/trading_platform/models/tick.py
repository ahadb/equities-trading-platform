"""Market tick domain model"""

from datetime import datetime

from pydantic import BaseModel, Field


class Tick(BaseModel):
    """Market tick model representing a price update"""

    symbol: str = Field(..., description="Security symbol")
    price: float = Field(..., gt=0, description="Current market price")
    ts: datetime = Field(default_factory=datetime.utcnow, description="Timestamp")

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}

