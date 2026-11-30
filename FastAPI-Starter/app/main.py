from fastapi import FastAPI
from scalar_fastapi import get_scalar_api_reference

from app.common.exceptions import register_exception_handlers
from app.core.config import settings
from app.features.health.router import router as health_router
from app.features.users.router import router as users_router

OPENAPI_TAGS = [
    {"name": "health", "description": "Health check"},
    {"name": "users", "description": "User management"},
]


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_tags=OPENAPI_TAGS,
        docs_url=None,
        redoc_url=None,
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(users_router, prefix="/users")

    @app.get("/docs", include_in_schema=False)
    async def scalar_docs():
        return get_scalar_api_reference(
            openapi_url=app.openapi_url,
            title=settings.PROJECT_NAME,
        )

    return app


app = create_app()
