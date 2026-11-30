from typing import Annotated

from fastapi import APIRouter, Depends

from .dependencies import get_user_service
from .schemas import UserCreate, UserRead
from .service import UserService

router = APIRouter(tags=["users"])


@router.post("", response_model=UserRead, status_code=201)
async def create_user(
    data: UserCreate,
    svc: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    return await svc.create(data)


@router.get("", response_model=list[UserRead])
async def list_users(
    svc: Annotated[UserService, Depends(get_user_service)],
    skip: int = 0,
    limit: int = 100,
) -> list[UserRead]:
    return await svc.list(skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: int,
    svc: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    return await svc.get_by_id(user_id)
