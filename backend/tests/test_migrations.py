import pytest
from alembic import command
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base
from tests.conftest import alembic_config


def test_migrations_create_every_model_table(migrated_engine: Engine) -> None:
    tables = set(inspect(migrated_engine).get_table_names())

    assert set(Base.metadata.tables) <= tables


def test_models_and_migrations_agree(migrated_engine: Engine) -> None:
    # Fails if a model changed without a migration.
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with migrated_engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == []


def test_downgrade_and_upgrade_again(migrated_engine: Engine) -> None:
    config = alembic_config()

    command.downgrade(config, "base")
    assert set(inspect(migrated_engine).get_table_names()) == {"alembic_version"}
    command.upgrade(config, "head")
    assert set(Base.metadata.tables) <= set(inspect(migrated_engine).get_table_names())


def test_database_rejects_an_unknown_status(db: Session) -> None:
    insert = text(
        "INSERT INTO jobs (id, title, status) VALUES (gen_random_uuid(), 'Test', 'hired')"
    )

    with pytest.raises(IntegrityError):
        db.execute(insert)
