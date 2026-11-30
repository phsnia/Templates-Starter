from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    PROJECT_NAME: str = "FastAPI VSA Template"
    DATABASE_URL: str = "mysql+asyncmy://root:secret@localhost:3306/app_db"
    TEST_DATABASE_URL: str = "mysql+asyncmy://root:secret@localhost:3306/app_db_test"
    DEBUG: bool = False


settings = Settings()
