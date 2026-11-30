from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.dependencies import get_db

from .repository import WarehouseRepository
from .service import WarehouseService


def get_warehouse_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> WarehouseRepository:
    return WarehouseRepository(db)


def get_warehouse_service(
    repo: Annotated[WarehouseRepository, Depends(get_warehouse_repo)],
) -> WarehouseService:
    return WarehouseService(repo)
