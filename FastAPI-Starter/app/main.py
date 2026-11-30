from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from scalar_fastapi import get_scalar_api_reference

from app.common.exceptions import register_exception_handlers
from app.core.config import settings
from app.features.health.router import router as health_router
from app.features.inventory.router import router as inventory_router
from app.features.products.router import router as products_router
from app.features.stock_movements.router import router as stock_movements_router
from app.features.users.router import router as users_router
from app.features.warehouses.router import router as warehouses_router
from app.infra.database import db_manager

OPENAPI_TAGS = [
    {"name": "health", "description": "Health check"},
    {"name": "users", "description": "User management"},
    {"name": "products", "description": "Product catalog"},
    {"name": "warehouses", "description": "Warehouses"},
    {"name": "inventory", "description": "Stock level per product and warehouse"},
    {"name": "stock-movements", "description": "Stock movement log"},
]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await db_manager.dispose()  # shutdown: close pooled connections


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=lifespan,
        title=settings.PROJECT_NAME,
        openapi_tags=OPENAPI_TAGS,
        docs_url=None,
        redoc_url=None,
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(users_router, prefix="/users")
    app.include_router(products_router, prefix="/products")
    app.include_router(warehouses_router, prefix="/warehouses")
    app.include_router(inventory_router, prefix="/inventory")
    app.include_router(stock_movements_router, prefix="/stock-movements")

    @app.get("/docs", include_in_schema=False)
    async def scalar_docs():
        return get_scalar_api_reference(
            openapi_url=app.openapi_url,
            title=settings.PROJECT_NAME,
        )

    return app


app = create_app()
