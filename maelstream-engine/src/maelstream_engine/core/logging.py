"""Logs a consola y a archivo rotativo (``data/logs/engine.log``)."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from maelstream_engine.core.config import Settings

LOGGER_NAME = "maelstream"
_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(settings: Settings) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(settings.log_level)
    if logger.handlers:  # ya configurado
        return logger

    formatter = logging.Formatter(_FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        settings.logs_dir / "engine.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logger.propagate = False
    return logger


def get_logger(name: str) -> logging.Logger:
    """Logger hijo con nombre corto.

    En ``maelstream_engine.core.x``, ``get_logger(__name__)`` devuelve ``maelstream.core.x``.
    """
    name = name.removeprefix("maelstream_engine").lstrip(".")
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)
