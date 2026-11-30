from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.products.dependencies import get_product_service
from app.features.products.service import ProductService
from app.features.warehouses.dependencies import get_warehouse_service
from app.features.warehouses.service import WarehouseService
from app.infra.dependencies import get_db

from .repository import StockMovementRepository
from .service import StockMovementService


def get_stock_movement_repo(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StockMovementRepository:
    return StockMovementRepository(db)


def get_stock_movement_service(
    repo: Annotated[StockMovementRepository, Depends(get_stock_movement_repo)],
    products: Annotated[ProductService, Depends(get_product_service)],
    warehouses: Annotated[WarehouseService, Depends(get_warehouse_service)],
) -> StockMovementService:
    return StockMovementService(repo, products, warehouses)
