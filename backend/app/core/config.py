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
    # The one seeded HR login (see core/auth.py). The defaults are for local demos only:
    # set your own in .env before the app is reachable by anyone else.
    hr_email: str = "hr@example.com"
    hr_password: str = "hiring-desk-demo"
    session_secret: str = Field(default="local-demo-secret-change-me", min_length=16)
    session_hours: int = Field(default=12, gt=0)
    # Browsers only send a Secure cookie over HTTPS; local demos run on plain HTTP.
    session_cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    # load_dotenv also exports the provider key for LangChain. Real env vars win.
    load_dotenv(ENV_FILE, override=False)
    return Settings()
