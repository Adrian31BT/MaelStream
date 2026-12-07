"""Puerta de entrada del módulo de detección. Otros módulos importan solo de aquí."""

from __future__ import annotations

from maelstream_engine.detection.transcriber import transcribe_range

__all__ = ["transcribe_range"]
