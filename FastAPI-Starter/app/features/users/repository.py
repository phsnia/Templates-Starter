from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError

from .models import User
from .schemas import UserCreate


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(self, data: UserCreate) -> User:
        user = User(**data.model_dump())
        self._db.add(user)
        try:
            await self._db.flush()
        except IntegrityError as e:  # unique(email); race-safe, unlike a pre-check
            raise ConflictError("Email already exists") from e
        await self._db.refresh(user)
        return user

    async def get_by_id(self, user_id: int) -> User | None:
        return await self._db.get(User, user_id)

    async def list(self, skip: int = 0, limit: int = 100) -> list[User]:
        result = await self._db.execute(select(User).order_by(User.id).offset(skip).limit(limit))
        return list(result.scalars().all())
