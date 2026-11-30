from app.common.exceptions import NotFoundError

from .models import Warehouse
from .repository import WarehouseRepository
from .schemas import WarehouseCreate, WarehouseRead


class WarehouseService:
    def __init__(self, repo: WarehouseRepository) -> None:
        self._repo = repo

    async def create(self, data: WarehouseCreate) -> WarehouseRead:
        warehouse = await self._repo.add(Warehouse(**data.model_dump()))
        return WarehouseRead.model_validate(warehouse)

    async def get_by_id(self, warehouse_id: str) -> WarehouseRead:
        warehouse = await self._repo.get_by_id(warehouse_id)
        if warehouse is None:
            raise NotFoundError(f"Warehouse {warehouse_id} not found")
        return WarehouseRead.model_validate(warehouse)

    async def list(self, skip: int, limit: int) -> list[WarehouseRead]:
        return [WarehouseRead.model_validate(w) for w in await self._repo.list(skip, limit)]
