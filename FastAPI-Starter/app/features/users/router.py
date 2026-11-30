from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.common.exceptions import ErrorResponse

from .dependencies import get_user_service
from .schemas import UserCreate, UserRead
from .service import UserService

router = APIRouter(tags=["users"])

Service = Annotated[UserService, Depends(get_user_service)]


@router.post(
    "",
    response_model=UserRead,
    status_code=201,
    summary="Create a user",
    responses={409: {"model": ErrorResponse, "description": "Email already exists"}},
)
async def create_user(data: UserCreate, svc: Service) -> UserRead:
    return await svc.create(data)


@router.get("", response_model=list[UserRead], summary="List users")
async def list_users(
    svc: Service,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UserRead]:
    return await svc.list(skip=skip, limit=limit)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Get a user by id",
    responses={404: {"model": ErrorResponse, "description": "User not found"}},
)
async def get_user(user_id: int, svc: Service) -> UserRead:
    return await svc.get_by_id(user_id)
