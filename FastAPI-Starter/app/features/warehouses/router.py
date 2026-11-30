from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_warehouse_service
from .schemas import WarehouseCreate, WarehouseRead
from .service import WarehouseService

router = APIRouter(tags=["warehouses"])

Service = Annotated[WarehouseService, Depends(get_warehouse_service)]


@router.post(
    "",
    response_model=WarehouseRead,
    status_code=201,
    summary="Create a warehouse",
    responses={409: {"model": ErrorResponse, "description": "Code already exists"}},
)
async def create_warehouse(data: WarehouseCreate, svc: Service) -> WarehouseRead:
    return await svc.create(data)


@router.get("", response_model=list[WarehouseRead], summary="List warehouses")
async def list_warehouses(svc: Service, page: PageParams) -> list[WarehouseRead]:
    return await svc.list(page.skip, page.limit)


@router.get(
    "/{warehouse_id}",
    response_model=WarehouseRead,
    summary="Get a warehouse by id",
    responses={404: {"model": ErrorResponse, "description": "Warehouse not found"}},
)
async def get_warehouse(warehouse_id: str, svc: Service) -> WarehouseRead:
    return await svc.get_by_id(warehouse_id)
