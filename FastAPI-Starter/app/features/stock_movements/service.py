from app.common.exceptions import NotFoundError
from app.features.products.service import ProductService
from app.features.warehouses.service import WarehouseService

from .models import StockMovement
from .repository import StockMovementRepository
from .schemas import StockMovementCreate, StockMovementRead


class StockMovementService:
    """Append-only movement log. shortcut: it does not update `inventory` quantities yet;
    add an InventoryService call here when stock levels must follow movements."""

    def __init__(
        self,
        repo: StockMovementRepository,
        products: ProductService,
        warehouses: WarehouseService,
    ) -> None:
        self._repo = repo
        self._products = products
        self._warehouses = warehouses

    async def create(self, data: StockMovementCreate) -> StockMovementRead:
        await self._products.get_by_id(data.product_id)  # 404 if missing
        await self._warehouses.get_by_id(data.warehouse_id)
        row = await self._repo.add(StockMovement(**data.model_dump()))
        return StockMovementRead.model_validate(row)

    async def get_by_id(self, movement_id: str) -> StockMovementRead:
        row = await self._repo.get_by_id(movement_id)
        if row is None:
            raise NotFoundError(f"Stock movement {movement_id} not found")
        return StockMovementRead.model_validate(row)

    async def list(
        self,
        skip: int,
        limit: int,
        product_id: str | None = None,
        warehouse_id: str | None = None,
    ) -> list[StockMovementRead]:
        where = []
        if product_id:
            where.append(StockMovement.product_id == product_id)
        if warehouse_id:
            where.append(StockMovement.warehouse_id == warehouse_id)
        rows = await self._repo.list(skip, limit, *where)
        return [StockMovementRead.model_validate(r) for r in rows]
