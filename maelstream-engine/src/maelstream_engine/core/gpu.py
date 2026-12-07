"""Detección de GPU NVIDIA y carga de las DLLs de CUDA (cuBLAS, cuDNN).

En Windows, CTranslate2 (motor de faster-whisper) no trae cuBLAS ni cuDNN: vienen
en los paquetes ``nvidia-*-cu12`` (extra ``gpu``) y hay que decirle a Windows dónde
están antes de cargar el modelo.
"""

from __future__ import annotations

import os
import sys
from functools import cache
from pathlib import Path

from maelstream_engine.core.logging import get_logger

log = get_logger(__name__)


def _nvidia_bin_dirs() -> list[Path]:
    try:
        import nvidia  # paquete "namespace" de los wheels nvidia-*-cu12
    except ImportError:
        return []
    return [b for root in nvidia.__path__ for b in sorted(Path(root).glob("*/bin")) if b.is_dir()]


@cache
def register_cuda_dlls() -> list[Path]:
    """Añade las carpetas de DLLs de NVIDIA a la búsqueda de Windows. Idempotente."""
    if sys.platform != "win32":
        return []
    dirs = _nvidia_bin_dirs()
    for folder in dirs:
        os.add_dll_directory(str(folder))
        # Algunas librerías usan LoadLibrary sin flags, que solo mira PATH.
        os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ.get('PATH', '')}"
    if dirs:
        log.debug("DLLs de CUDA registradas: %s", ", ".join(str(d) for d in dirs))
    return dirs


def cuda_device_count() -> int:
    """Número de GPUs NVIDIA utilizables por CTranslate2 (0 si no hay o falla)."""
    register_cuda_dlls()
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count()
    except Exception:  # noqa: BLE001 — sin GPU usable no es un error
        return 0
