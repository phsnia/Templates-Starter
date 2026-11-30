from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.products.dependencies import get_product_service
from app.features.products.service import ProductService
from app.features.warehouses.dependencies import get_warehouse_service
from app.features.warehouses.service import WarehouseService
from app.infra.dependencies import get_db

from .repository import InventoryRepository
from .service import InventoryService


def get_inventory_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> InventoryRepository:
    return InventoryRepository(db)


def get_inventory_service(
    repo: Annotated[InventoryRepository, Depends(get_inventory_repo)],
    products: Annotated[ProductService, Depends(get_product_service)],
    warehouses: Annotated[WarehouseService, Depends(get_warehouse_service)],
) -> InventoryService:
    return InventoryService(repo, products, warehouses)
