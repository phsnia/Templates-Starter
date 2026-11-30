from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError


class BaseRepository[T]:
    """add / get_by_id / list for one model; subclasses only set `model`."""

    model: type[T]

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def add(self, entity: T) -> T:
        self._db.add(entity)
        try:
            await self._db.flush()
        except IntegrityError as e:  # unique violation; race-safe, unlike a pre-check
            raise ConflictError("Already exists (duplicate unique value)") from e
        await self._db.refresh(entity)  # load server-side defaults (timestamps)
        return entity

    async def get_by_id(self, entity_id: str) -> T | None:
        return await self._db.get(self.model, entity_id)

    async def list(self, skip: int, limit: int, *where) -> list[T]:
        stmt = (
            select(self.model)
            .where(*where)
            .order_by(self.model.created_at, self.model.id)  # stable pagination
            .offset(skip)
            .limit(limit)
        )
        return list((await self._db.execute(stmt)).scalars().all())
