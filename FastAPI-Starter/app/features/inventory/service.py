from app.common.exceptions import NotFoundError
from app.features.products.service import ProductService
from app.features.warehouses.service import WarehouseService

from .models import Inventory
from .repository import InventoryRepository
from .schemas import InventoryCreate, InventoryRead


class InventoryService:
    def __init__(
        self,
        repo: InventoryRepository,
        products: ProductService,
        warehouses: WarehouseService,
    ) -> None:
        self._repo = repo
        self._products = products
        self._warehouses = warehouses

    async def create(self, data: InventoryCreate) -> InventoryRead:
        await self._products.get_by_id(data.product_id)  # 404 if missing
        await self._warehouses.get_by_id(data.warehouse_id)
        row = await self._repo.add(Inventory(**data.model_dump()))
        return InventoryRead.model_validate(row)

    async def get_by_id(self, inventory_id: str) -> InventoryRead:
        row = await self._repo.get_by_id(inventory_id)
        if row is None:
            raise NotFoundError(f"Inventory {inventory_id} not found")
        return InventoryRead.model_validate(row)

    async def list(
        self,
        skip: int,
        limit: int,
        product_id: str | None = None,
        warehouse_id: str | None = None,
    ) -> list[InventoryRead]:
        where = []
        if product_id:
            where.append(Inventory.product_id == product_id)
        if warehouse_id:
            where.append(Inventory.warehouse_id == warehouse_id)
        rows = await self._repo.list(skip, limit, *where)
        return [InventoryRead.model_validate(r) for r in rows]
