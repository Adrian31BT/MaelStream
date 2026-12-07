"""Los tests usan el PostgreSQL de docker compose, base de datos ``maelstream_test``.

Antes de empezar: ``docker compose up -d`` (en maelstream-cloud/).
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

import maelstream_cloud
from maelstream_cloud.config import get_settings
from maelstream_cloud.db import get_engine, get_sessionmaker, reset_db_state
from maelstream_cloud.main import create_app
from maelstream_cloud.models import Base
from maelstream_cloud.security.keys import get_private_key

TEST_DATABASE_URL = os.environ.get(
    "CLOUD_TEST_DATABASE_URL",
    "postgresql+pg8000://maelstream:maelstream@localhost:5433/maelstream_test",
)
MIGRATIONS_DIR = Path(maelstream_cloud.__file__).parent / "migrations"

PASSWORD = "ClaveSegura123"


def _reset_caches() -> None:
    get_settings.cache_clear()
    get_private_key.cache_clear()
    reset_db_state()


@pytest.fixture(scope="session", autouse=True)
def test_database(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Base de datos de tests vacía + migraciones aplicadas, una vez por ejecución."""
    mp = pytest.MonkeyPatch()
    mp.setenv("CLOUD_ENV", "test")
    mp.setenv("CLOUD_DATABASE_URL", TEST_DATABASE_URL)
    mp.setenv("CLOUD_JWT_PRIVATE_KEY_FILE", str(tmp_path_factory.mktemp("keys") / "jwt.pem"))
    _reset_caches()

    engine = create_engine(TEST_DATABASE_URL)
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    except Exception as exc:  # noqa: BLE001
        pytest.exit(
            f"PostgreSQL de tests no responde ({exc}).\n"
            "Levántalo con: docker compose up -d   (en maelstream-cloud/)",
            returncode=1,
        )
    finally:
        engine.dispose()

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")

    yield
    _reset_caches()
    mp.undo()


@pytest.fixture(autouse=True)
def clean_tables() -> None:
    """Cada test empieza con las tablas vacías."""
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sessionmaker()() as session:
        yield session


def register(client: TestClient, email: str = "juan@correo.com", password: str = PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client: TestClient, email: str = "juan@correo.com", password: str = PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
