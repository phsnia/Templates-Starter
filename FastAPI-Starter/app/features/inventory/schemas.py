from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator


class InventoryCreate(BaseModel):
    product_id: str = Field(min_length=1, max_length=36)
    warehouse_id: str = Field(min_length=1, max_length=36)
    quantity: int = Field(default=0, ge=0)
    reserved_quantity: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _reserved_within_quantity(self) -> Self:
        if self.reserved_quantity > self.quantity:
            raise ValueError("reserved_quantity cannot exceed quantity")
        return self


class InventoryRead(BaseModel):
    id: str
    product_id: str
    warehouse_id: str
    quantity: int
    reserved_quantity: int
    created_at: datetime | None
    updated_at: datetime | None

    model_config = {"from_attributes": True}
