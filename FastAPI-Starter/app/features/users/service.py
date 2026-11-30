from app.common.exceptions import NotFoundError

from .repository import UserRepository
from .schemas import UserCreate, UserRead


class UserService:
    def __init__(self, repo: UserRepository) -> None:
        self._repo = repo

    async def create(self, data: UserCreate) -> UserRead:
        user = await self._repo.create(data)
        return UserRead.model_validate(user)

    async def get_by_id(self, user_id: int) -> UserRead:
        user = await self._repo.get_by_id(user_id)
        if user is None:
            raise NotFoundError(f"User {user_id} not found")
        return UserRead.model_validate(user)

    async def list(self, skip: int = 0, limit: int = 100) -> list[UserRead]:
        users = await self._repo.list(skip=skip, limit=limit)
        return [UserRead.model_validate(u) for u in users]
