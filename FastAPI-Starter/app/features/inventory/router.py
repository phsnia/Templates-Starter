from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_inventory_service
from .schemas import InventoryCreate, InventoryRead
from .service import InventoryService

router = APIRouter(tags=["inventory"])

Service = Annotated[InventoryService, Depends(get_inventory_service)]


@router.post(
    "",
    response_model=InventoryRead,
    status_code=201,
    summary="Create an inventory row for a product in a warehouse",
    responses={
        404: {"model": ErrorResponse, "description": "Product or warehouse not found"},
        409: {"model": ErrorResponse, "description": "Row already exists for this pair"},
    },
)
async def create_inventory(data: InventoryCreate, svc: Service) -> InventoryRead:
    return await svc.create(data)


@router.get("", response_model=list[InventoryRead], summary="List inventory rows")
async def list_inventory(
    svc: Service,
    page: PageParams,
    product_id: str | None = None,
    warehouse_id: str | None = None,
) -> list[InventoryRead]:
    return await svc.list(page.skip, page.limit, product_id, warehouse_id)


@router.get(
    "/{inventory_id}",
    response_model=InventoryRead,
    summary="Get an inventory row by id",
    responses={404: {"model": ErrorResponse, "description": "Inventory not found"}},
)
async def get_inventory(inventory_id: str, svc: Service) -> InventoryRead:
    return await svc.get_by_id(inventory_id)
