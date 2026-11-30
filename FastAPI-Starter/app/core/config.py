from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    PROJECT_NAME: str = "FastAPI VSA Template"
    DEBUG: bool = False

    DB_PROVIDER: Literal["mysql", "sqlite"] = "sqlite"
    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    TEST_DATABASE_URL: str = "sqlite+aiosqlite:///:memory:"
    DB_POOL_SIZE: int = 5  # pool params apply to MySQL only
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800

    @model_validator(mode="after")
    def _url_matches_provider(self) -> Self:
        # fail fast on e.g. DB_PROVIDER=mysql with a sqlite URL
        if make_url(self.DATABASE_URL).get_backend_name() != self.DB_PROVIDER:
            raise ValueError("DATABASE_URL scheme does not match DB_PROVIDER")
        return self


settings = Settings()
