from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

MovementType = Literal["IN", "OUT", "ADJUSTMENT", "TRANSFER_IN", "TRANSFER_OUT"]


class StockMovementCreate(BaseModel):
    product_id: str = Field(min_length=1, max_length=36)
    warehouse_id: str = Field(min_length=1, max_length=36)
    type: MovementType
    quantity: int = Field(gt=0)
    reference_id: str | None = Field(default=None, max_length=36)
    note: str | None = None


class StockMovementRead(BaseModel):
    id: str
    product_id: str
    warehouse_id: str
    type: MovementType
    quantity: int
    reference_id: str | None
    note: str | None
    created_at: datetime | None

    model_config = {"from_attributes": True}
