"""Arranque común de la CLI, la API y (más adelante) el worker."""

from __future__ import annotations

from maelstream_engine.core.config import Settings, get_settings
from maelstream_engine.core.logging import get_logger, setup_logging
from maelstream_engine.core.migrations import upgrade_db
from maelstream_engine.core.paths import ensure_app_dirs


def bootstrap() -> Settings:
    """Carpetas + logs + base de datos al día. Es seguro llamarlo varias veces."""
    settings = get_settings()
    ensure_app_dirs(settings)
    setup_logging(settings)
    upgrade_db()
    get_logger(__name__).debug("Engine listo. Datos en %s", settings.data_dir)
    return settings
