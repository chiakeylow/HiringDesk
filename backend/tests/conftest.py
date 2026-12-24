"""Database fixtures. Tests that use `db` need PostgreSQL (docker compose up db)."""

import os

# Tests never call a real LLM, whatever .env says. Real env vars win over .env.
os.environ["LLM_FAKE"] = "true"

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import get_session
from app.llm.gateway import LlmGateway, get_gateway
from app.main import app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://hiring:hiring@localhost:5432/hiring_test"
)
BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    return config


def _recreate_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError as error:
        raise RuntimeError(
            "Database tests need PostgreSQL. Start it with: docker compose up -d db"
        ) from error
    finally:
        admin.dispose()


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    _recreate_test_database()
    command.upgrade(alembic_config(), "head")
    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def log_sessions(migrated_engine: Engine) -> sessionmaker[Session]:
    """Separate sessions for LLM call logs, which commit on their own."""
    return sessionmaker(bind=migrated_engine)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    """A session whose work, commits included, is rolled back after the test."""
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        # Same expire_on_commit as the app (core/database.py), so tests see what it sees.
        session = Session(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def anon_client(db: Session, log_sessions: sessionmaker[Session]) -> Iterator[TestClient]:
    """The app on the test database with the fake LLM, not logged in."""
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_gateway] = lambda: LlmGateway(Settings(), log_sessions)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(anon_client: TestClient) -> TestClient:
    """Logged in as the seeded HR user."""
    settings = Settings()
    response = anon_client.post(
        "/auth/login", json={"email": settings.hr_email, "password": settings.hr_password}
    )
    assert response.status_code == 200, response.text
    return anon_client
