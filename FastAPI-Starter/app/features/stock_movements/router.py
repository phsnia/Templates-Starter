from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_stock_movement_service
from .schemas import StockMovementCreate, StockMovementRead
from .service import StockMovementService

router = APIRouter(tags=["stock-movements"])

Service = Annotated[StockMovementService, Depends(get_stock_movement_service)]


@router.post(
    "",
    response_model=StockMovementRead,
    status_code=201,
    summary="Record a stock movement",
    responses={404: {"model": ErrorResponse, "description": "Product or warehouse not found"}},
)
async def create_stock_movement(data: StockMovementCreate, svc: Service) -> StockMovementRead:
    return await svc.create(data)


@router.get("", response_model=list[StockMovementRead], summary="List stock movements")
async def list_stock_movements(
    svc: Service,
    page: PageParams,
    product_id: str | None = None,
    warehouse_id: str | None = None,
) -> list[StockMovementRead]:
    return await svc.list(page.skip, page.limit, product_id, warehouse_id)


@router.get(
    "/{movement_id}",
    response_model=StockMovementRead,
    summary="Get a stock movement by id",
    responses={404: {"model": ErrorResponse, "description": "Stock movement not found"}},
)
async def get_stock_movement(movement_id: str, svc: Service) -> StockMovementRead:
    return await svc.get_by_id(movement_id)
