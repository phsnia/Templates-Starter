from fastapi import FastAPI

from app.common.exceptions import register_exception_handlers
from app.features.health.router import router as health_router
from app.features.users.router import router as users_router


def create_app() -> FastAPI:
    app = FastAPI(title="FastAPI VSA Template")
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(users_router, prefix="/users")
    return app


app = create_app()
