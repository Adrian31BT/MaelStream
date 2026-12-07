from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from maelstream_engine.core.config import Settings
from maelstream_engine.core.db import get_engine
from maelstream_engine.models import Base


def test_bootstrap_creates_database(settings: Settings) -> None:
    assert settings.db_path.exists()
    tables = set(inspect(get_engine()).get_table_names())
    assert set(Base.metadata.tables) <= tables


def test_migrations_match_models(settings: Settings) -> None:
    """Si falla: cambiaste un modelo sin crear la migración (alembic revision --autogenerate)."""
    with get_engine().connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)
    assert diff == []


def test_bootstrap_is_idempotent(settings: Settings) -> None:
    from maelstream_engine.core.bootstrap import bootstrap

    bootstrap()
    bootstrap()
