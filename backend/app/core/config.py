from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

# The repo-root .env, used when running outside Docker. Docker Compose passes variables itself.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """All settings come from environment variables."""

    database_url: str = "postgresql+psycopg://hiring:hiring@localhost:5432/hiring"
    log_level: str = "INFO"
    # "provider:model", passed to LangChain's init_chat_model. The provider's key
    # (e.g. OPENAI_API_KEY) is read from the environment by its LangChain package.
    llm_model: str = "openai:gpt-6-luna"
    # Fixed replies, no API key needed. On by default for tests and demos.
    llm_fake: bool = True
    llm_timeout_seconds: float = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    # load_dotenv also exports the provider key for LangChain. Real env vars win.
    load_dotenv(ENV_FILE, override=False)
    return Settings()
