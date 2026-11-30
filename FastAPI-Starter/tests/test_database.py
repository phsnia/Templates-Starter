import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.infra.database.factory import DatabaseEngineFactory


def test_unknown_provider_raises() -> None:
    with pytest.raises(ValueError, match="Unsupported"):
        DatabaseEngineFactory.create("postgres", "sqlite+aiosqlite:///:memory:", Settings())


def test_settings_reject_mismatched_url() -> None:
    with pytest.raises(ValueError, match="does not match"):
        Settings(DB_PROVIDER="mysql", DATABASE_URL="sqlite+aiosqlite:///:memory:")


def test_mysql_engine_dialect() -> None:
    engine = DatabaseEngineFactory.create(
        "mysql", "mysql+asyncmy://u:p@localhost/db", Settings()
    )  # lazy: no connection is opened
    assert isinstance(engine, AsyncEngine)
    assert engine.dialect.name == "mysql"


async def test_sqlite_pragmas() -> None:
    engine = DatabaseEngineFactory.create("sqlite", "sqlite+aiosqlite:///:memory:", Settings())
    async with engine.connect() as conn:
        assert engine.dialect.name == "sqlite"
        assert (await conn.execute(text("PRAGMA foreign_keys"))).scalar() == 1
    await engine.dispose()
