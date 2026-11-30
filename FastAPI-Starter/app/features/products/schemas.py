from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)


class ProductRead(BaseModel):
    id: str
    sku: str
    name: str
    description: str | None
    price: Decimal
    is_active: bool | None
    created_at: datetime | None
    updated_at: datetime | None

    model_config = {"from_attributes": True}
