from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.dependencies import get_db

from .repository import ProductRepository
from .service import ProductService


def get_product_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> ProductRepository:
    return ProductRepository(db)


def get_product_service(
    repo: Annotated[ProductRepository, Depends(get_product_repo)],
) -> ProductService:
    return ProductService(repo)
