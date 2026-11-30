from collections.abc import Callable
from typing import ClassVar

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings

from .strategies import DatabaseEngineStrategy, MySQLStrategy, SQLiteStrategy

StrategyBuilder = Callable[[Settings], DatabaseEngineStrategy]


class DatabaseEngineFactory:
    _registry: ClassVar[dict[str, StrategyBuilder]] = {}

    @classmethod
    def register(cls, provider: str, builder: StrategyBuilder) -> None:
        cls._registry[provider] = builder

    @classmethod
    def create(cls, provider: str, url: str, settings: Settings) -> AsyncEngine:
        try:
            builder = cls._registry[provider]
        except KeyError:
            raise ValueError(f"Unsupported DB_PROVIDER: {provider!r}") from None
        return builder(settings).create_engine(url, echo=settings.DEBUG)


DatabaseEngineFactory.register(
    "mysql",
    lambda s: MySQLStrategy(s.DB_POOL_SIZE, s.DB_MAX_OVERFLOW, s.DB_POOL_RECYCLE),
)
DatabaseEngineFactory.register("sqlite", lambda _: SQLiteStrategy())
