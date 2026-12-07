"""Localizar y ejecutar FFmpeg / FFprobe."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from maelstream_engine.core.logging import get_logger

log = get_logger(__name__)

INSTALL_HINT = "Instálalo con: winget install --id Gyan.FFmpeg -e   (y reinicia la terminal)"

# Líneas de `-progress`: clave=valor con la clave en minúsculas (frame=, fps=, out_time_us=...)
_PROGRESS_LINE = re.compile(r"^[a-z0-9_:]+=")

# Evita que aparezca una ventana de consola al llamar a FFmpeg desde la app de escritorio.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class FFmpegError(RuntimeError):
    pass


class FFmpegNotFoundError(FFmpegError):
    pass


@cache
def find_binary(name: str) -> Path:
    """Ruta de ``ffmpeg`` / ``ffprobe``: primero el PATH y luego donde los instala winget."""
    found = shutil.which(name)
    if found:
        return Path(found)
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            winget = Path(local) / "Microsoft" / "WinGet"
            link = winget / "Links" / f"{name}.exe"
            if link.exists():
                return link
            for candidate in sorted(
                (winget / "Packages").glob(f"Gyan.FFmpeg*/*/bin/{name}.exe"), reverse=True
            ):
                return candidate
    raise FFmpegNotFoundError(f"No se encuentra {name}. {INSTALL_HINT}")


@dataclass(frozen=True)
class MediaInfo:
    duration_s: float
    width: int | None
    height: int | None
    fps: float | None
    has_audio: bool
    video_codec: str | None


def _fps(value: str | None) -> float | None:
    if not value or "/" not in value:
        return None
    num, den = value.split("/", 1)
    try:
        return float(num) / float(den) if float(den) else None
    except ValueError:
        return None


def probe(path: Path) -> MediaInfo:
    """Duración, resolución y pistas de un archivo de video/audio."""
    result = subprocess.run(
        [
            str(find_binary("ffprobe")),
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NO_WINDOW,
    )  # fmt: skip
    if result.returncode != 0:
        raise FFmpegError(f"No se puede leer {path.name}: {result.stderr.strip()[-300:]}")
    data = json.loads(result.stdout or "{}")
    streams = data.get("streams", [])
    video = next(
        (
            s
            for s in streams
            if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    duration = float(data.get("format", {}).get("duration") or 0)
    return MediaInfo(
        duration_s=duration,
        width=video.get("width") if video else None,
        height=video.get("height") if video else None,
        fps=_fps(video.get("avg_frame_rate")) if video else None,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        video_codec=video.get("codec_name") if video else None,
    )


@cache
def has_nvenc() -> bool:
    """¿Se puede codificar video con la GPU NVIDIA (h264_nvenc)?"""
    try:
        result = subprocess.run(
            [
                str(find_binary("ffmpeg")),
                "-hide_banner", "-loglevel", "error", "-nostdin",
                "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2",
                "-c:v", "h264_nvenc",
                "-f", "null", "-",
            ],
            capture_output=True,
            creationflags=_NO_WINDOW,
            timeout=30,
        )  # fmt: skip
    except (FFmpegNotFoundError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def video_encoder_args(*, prefer_gpu: bool = True) -> list[str]:
    """Argumentos del codificador H.264: GPU (NVENC) si se puede, si no CPU (x264)."""
    if prefer_gpu and has_nvenc():
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21", "-b:v", "0",
                "-pix_fmt", "yuv420p"]  # fmt: skip
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]


def run_ffmpeg(
    args: Sequence[str],
    *,
    cwd: Path | None = None,
    duration_s: float | None = None,
    on_progress: Callable[[float], None] | None = None,
) -> None:
    """Ejecuta FFmpeg. ``on_progress`` recibe 0.0–1.0 si se conoce la duración de salida."""
    cmd = [
        str(find_binary("ffmpeg")),
        "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-progress", "pipe:1", "-stats_period", "0.5",
        *map(str, args),
    ]  # fmt: skip
    log.debug("ffmpeg %s", " ".join(cmd[1:]))
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # los errores y el progreso llegan por el mismo canal
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NO_WINDOW,
    )
    tail: deque[str] = deque(maxlen=40)
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if line.startswith("out_time_us="):
            if on_progress and duration_s:
                try:
                    done = int(line.split("=", 1)[1]) / 1_000_000
                except ValueError:
                    continue
                on_progress(max(0.0, min(1.0, done / duration_s)))
        elif not _PROGRESS_LINE.match(line):
            tail.append(line)  # lo que no es progreso son mensajes de error
    if proc.wait() != 0:
        raise FFmpegError("FFmpeg falló:\n" + "\n".join(tail))
    if on_progress:
        on_progress(1.0)


def ffmpeg_version() -> str:
    result = subprocess.run(
        [str(find_binary("ffmpeg")), "-version"],
        capture_output=True,
        text=True,
        creationflags=_NO_WINDOW,
    )
    first = result.stdout.splitlines()[0] if result.stdout else ""
    return first.removeprefix("ffmpeg version ").split(" Copyright")[0]
