"""Diagnóstico del PC: ¿está todo lo necesario para procesar videos?"""

from __future__ import annotations

import importlib.metadata
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum

from maelstream_engine.core.config import Settings, get_settings
from maelstream_engine.core.ffmpeg import (
    FFmpegNotFoundError,
    ffmpeg_version,
    find_binary,
    has_nvenc,
)
from maelstream_engine.core.gpu import cuda_device_count, register_cuda_dlls

MIN_FREE_GB = 20


class Level(StrEnum):
    OK = "ok"
    WARN = "warn"  # funciona, pero con limitaciones
    FAIL = "fail"  # no se puede continuar


@dataclass(frozen=True)
class Check:
    name: str
    level: Level
    detail: str
    hint: str | None = None


def _check_python() -> Check:
    v = sys.version_info
    version = f"{v.major}.{v.minor}.{v.micro}"
    if v >= (3, 12):
        return Check("Python", Level.OK, version)
    return Check("Python", Level.FAIL, version, "Se necesita Python 3.12 o superior")


def _check_ffmpeg() -> list[Check]:
    checks: list[Check] = []
    try:
        checks.append(Check("FFmpeg", Level.OK, ffmpeg_version()))
    except FFmpegNotFoundError as exc:
        return [Check("FFmpeg", Level.FAIL, "no encontrado", str(exc))]
    try:
        find_binary("ffprobe")
        checks.append(Check("FFprobe", Level.OK, "encontrado"))
    except FFmpegNotFoundError as exc:
        checks.append(Check("FFprobe", Level.FAIL, "no encontrado", str(exc)))
    if has_nvenc():
        checks.append(Check("Codificación por GPU (NVENC)", Level.OK, "disponible"))
    else:
        checks.append(
            Check(
                "Codificación por GPU (NVENC)",
                Level.WARN,
                "no disponible: se usará la CPU (más lento)",
                "Actualiza los drivers de NVIDIA si tienes una GPU compatible",
            )
        )
    return checks


def _gpu_name() -> str | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.splitlines()[0] if out else None


def _check_whisper_engine() -> Check:
    """¿Se puede cargar ctranslate2, el motor de Whisper? Smart App Control puede bloquearlo."""
    try:
        import ctranslate2

        return Check("Motor de Whisper (ctranslate2)", Level.OK, ctranslate2.__version__)
    except OSError as exc:
        blocked = getattr(exc, "winerror", None) == 4551
        return Check(
            "Motor de Whisper (ctranslate2)",
            Level.FAIL,
            "bloqueado por Windows (Smart App Control)" if blocked else str(exc),
            "Windows bloquea esta versión por no estar firmada. Instala una anterior: "
            'pip install "ctranslate2>=4.6.1,<4.9.1"'
            if blocked
            else None,
        )
    except ImportError as exc:
        return Check("Motor de Whisper (ctranslate2)", Level.FAIL, f"no instalado ({exc})")


def _check_gpu() -> Check:
    name = _gpu_name()
    dirs = register_cuda_dlls()
    count = cuda_device_count()
    if count > 0:
        return Check("GPU para transcribir (CUDA)", Level.OK, name or f"{count} GPU(s)")
    hint = (
        'Instala las librerías de CUDA: pip install -e ".[gpu]"'
        if name and not dirs
        else "Sin GPU NVIDIA usable, Whisper funcionará con la CPU (más lento)"
    )
    return Check("GPU para transcribir (CUDA)", Level.WARN, name or "no detectada", hint)


def _version(package: str) -> str | None:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def _check_packages() -> list[Check]:
    checks = []
    for package, purpose in (("yt-dlp", "descargar VODs"), ("faster-whisper", "transcribir")):
        version = _version(package)
        if version:
            checks.append(Check(package, Level.OK, version))
        else:
            checks.append(
                Check(package, Level.FAIL, f"no instalado ({purpose})", 'pip install -e ".[dev]"')
            )
    return checks


def _check_disk(settings: Settings) -> Check:
    settings.media_root.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(settings.media_root).free / 1024**3
    detail = f"{free_gb:.0f} GB libres en {settings.media_root.anchor or settings.media_root}"
    if free_gb >= MIN_FREE_GB:
        return Check("Espacio en disco", Level.OK, detail)
    return Check(
        "Espacio en disco",
        Level.WARN,
        detail,
        f"Un stream de varias horas ocupa varios GB; se recomiendan {MIN_FREE_GB} GB libres",
    )


def _check_data_dir(settings: Settings) -> Check:
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        probe = settings.data_dir / ".write-test"
        probe.write_text("ok")
        probe.unlink()
    except OSError as exc:
        return Check("Carpeta de datos", Level.FAIL, f"{settings.data_dir}: {exc}")
    return Check("Carpeta de datos", Level.OK, str(settings.data_dir))


def run_checks(settings: Settings | None = None) -> list[Check]:
    s = settings or get_settings()
    return [
        _check_python(),
        *_check_ffmpeg(),
        _check_whisper_engine(),
        _check_gpu(),
        *_check_packages(),
        _check_disk(s),
        _check_data_dir(s),
    ]
