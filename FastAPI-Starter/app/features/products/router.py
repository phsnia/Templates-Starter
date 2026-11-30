from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_product_service
from .schemas import ProductCreate, ProductRead
from .service import ProductService

router = APIRouter(tags=["products"])

Service = Annotated[ProductService, Depends(get_product_service)]


@router.post(
    "",
    response_model=ProductRead,
    status_code=201,
    summary="Create a product",
    responses={409: {"model": ErrorResponse, "description": "SKU already exists"}},
)
async def create_product(data: ProductCreate, svc: Service) -> ProductRead:
    return await svc.create(data)


@router.get("", response_model=list[ProductRead], summary="List products")
async def list_products(svc: Service, page: PageParams) -> list[ProductRead]:
    return await svc.list(page.skip, page.limit)


@router.get(
    "/{product_id}",
    response_model=ProductRead,
    summary="Get a product by id",
    responses={404: {"model": ErrorResponse, "description": "Product not found"}},
)
async def get_product(product_id: str, svc: Service) -> ProductRead:
    return await svc.get_by_id(product_id)
