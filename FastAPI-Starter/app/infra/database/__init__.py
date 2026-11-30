from app.core.config import settings

from .base import Base, CreatedAtMixin, TimestampMixin
from .factory import DatabaseEngineFactory
from .session import DatabaseSessionManager

db_manager = DatabaseSessionManager(
    DatabaseEngineFactory.create(settings.DB_PROVIDER, settings.DATABASE_URL, settings)
)
get_db_session = db_manager.get_db_session

__all__ = ["Base", "CreatedAtMixin", "TimestampMixin", "db_manager", "get_db_session"]
