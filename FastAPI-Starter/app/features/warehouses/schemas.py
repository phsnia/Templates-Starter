from datetime import datetime

from pydantic import BaseModel, Field


class WarehouseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str = Field(min_length=1, max_length=100)
    address: str | None = None


class WarehouseRead(BaseModel):
    id: str
    name: str
    code: str
    address: str | None
    is_active: bool | None
    created_at: datetime | None
    updated_at: datetime | None

    model_config = {"from_attributes": True}
