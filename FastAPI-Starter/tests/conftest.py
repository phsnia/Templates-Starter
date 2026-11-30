import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.features.inventory.models  # noqa: F401  (register tables on Base.metadata)
import app.features.products.models  # noqa: F401
import app.features.stock_movements.models  # noqa: F401
import app.features.users.models  # noqa: F401
import app.features.warehouses.models  # noqa: F401
from app.core.config import settings
from app.infra.database import Base
from app.infra.database.factory import DatabaseEngineFactory
from app.infra.dependencies import get_db
from app.main import app

# default: in-memory SQLite; set TEST_DATABASE_URL=mysql+asyncmy://... to run on MySQL
provider = make_url(settings.TEST_DATABASE_URL).get_backend_name()
engine = DatabaseEngineFactory.create(provider, settings.TEST_DATABASE_URL, settings)
TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session():
    async with TestSession() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
