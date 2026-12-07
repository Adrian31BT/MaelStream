"""Tiempos escritos por personas: ``90``, ``1:30``, ``01:02:03``, ``1:02:03.5``."""

from __future__ import annotations


def parse_time(text: str) -> float:
    """Convierte ``[[h:]m:]s[.ms]`` a segundos. Lanza ValueError si no es válido."""
    raw = text.strip()
    if not raw:
        raise ValueError("Tiempo vacío")
    parts = raw.split(":")
    if len(parts) > 3:
        raise ValueError(f"Tiempo no válido: {text!r} (usa h:mm:ss, m:ss o segundos)")
    try:
        numbers = [float(p) for p in parts]
    except ValueError as exc:
        raise ValueError(f"Tiempo no válido: {text!r} (usa h:mm:ss, m:ss o segundos)") from exc
    if any(n < 0 for n in numbers):
        raise ValueError(f"Tiempo no válido: {text!r} (no puede ser negativo)")
    if len(numbers) > 1 and any(n >= 60 for n in numbers[1:]):
        raise ValueError(f"Tiempo no válido: {text!r} (minutos y segundos deben ser menores de 60)")
    seconds = 0.0
    for n in numbers:
        seconds = seconds * 60 + n
    return seconds


def format_time(seconds: float) -> str:
    """Segundos → ``h:mm:ss`` (o ``m:ss`` si dura menos de una hora)."""
    total = int(round(seconds))
    h, rest = divmod(total, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
