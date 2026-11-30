from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import StaticPool


class DatabaseEngineStrategy(Protocol):
    def create_engine(self, url: str, *, echo: bool = False) -> AsyncEngine: ...


@dataclass(frozen=True)
class MySQLStrategy:
    pool_size: int = 5
    max_overflow: int = 10
    pool_recycle: int = 1800  # keep below MySQL wait_timeout

    def create_engine(self, url: str, *, echo: bool = False) -> AsyncEngine:
        return create_async_engine(
            url,
            echo=echo,
            pool_pre_ping=True,
            pool_recycle=self.pool_recycle,
            pool_size=self.pool_size,
            max_overflow=self.max_overflow,
        )


class SQLiteStrategy:
    def create_engine(self, url: str, *, echo: bool = False) -> AsyncEngine:
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in url:
            # one shared connection, otherwise every checkout is a new empty DB
            kwargs["poolclass"] = StaticPool
        engine = create_async_engine(url, echo=echo, **kwargs)

        @event.listens_for(engine.sync_engine, "connect")
        def _set_pragmas(dbapi_conn, _record) -> None:  # runs on every new connection
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")  # off by default in SQLite
            cur.execute("PRAGMA journal_mode=WAL")  # no-op for :memory:
            cur.close()

        return engine
