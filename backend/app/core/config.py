from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings come from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://hiring:hiring@localhost:5432/hiring"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
