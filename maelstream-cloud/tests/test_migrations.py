from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from maelstream_cloud.db import get_engine
from maelstream_cloud.models import Base


def test_migrations_match_models() -> None:
    """Si falla: cambiaste un modelo sin crear la migración (alembic revision --autogenerate)."""
    with get_engine().connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []
