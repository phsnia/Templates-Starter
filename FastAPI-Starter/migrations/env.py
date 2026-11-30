import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

import app.features.inventory.models  # noqa: F401  (register every slice's models on Base.metadata)
import app.features.products.models  # noqa: F401
import app.features.stock_movements.models  # noqa: F401
import app.features.users.models  # noqa: F401
import app.features.warehouses.models  # noqa: F401
from app.core.config import settings
from app.infra.database import Base
from app.infra.database.factory import DatabaseEngineFactory

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=settings.DB_PROVIDER == "sqlite",  # SQLite ALTER TABLE support
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = DatabaseEngineFactory.create(settings.DB_PROVIDER, settings.DATABASE_URL, settings)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


run_migrations_online()
