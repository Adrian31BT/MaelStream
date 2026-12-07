"""Descarga de VODs con yt-dlp (Kick, Twitch, YouTube...)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from maelstream_engine.core.ffmpeg import find_binary
from maelstream_engine.core.logging import get_logger

log = get_logger(__name__)

# Hasta 1080p: más resolución no mejora un clip vertical y multiplica el tamaño.
VIDEO_FORMAT = "bv*[height<=1080]+ba/b[height<=1080]/b"


class DownloadError(Exception):
    pass


@dataclass(frozen=True)
class DownloadedVideo:
    path: Path
    title: str | None
    duration_s: float | None
    uploader: str | None
    extractor: str | None


def download_vod(
    url: str,
    dest_dir: Path,
    *,
    on_progress: Callable[[float], None] | None = None,
) -> DownloadedVideo:
    """Descarga ``url`` en ``dest_dir`` como MP4. ``on_progress`` recibe 0.0–1.0."""
    import yt_dlp
    from yt_dlp.utils import DownloadError as YtDlpError

    dest_dir.mkdir(parents=True, exist_ok=True)

    def hook(status: dict[str, Any]) -> None:
        if on_progress and status.get("status") == "downloading":
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            done = status.get("downloaded_bytes")
            if total and done:
                on_progress(min(1.0, done / total))

    options: dict[str, Any] = {
        "format": VIDEO_FORMAT,
        "merge_output_format": "mp4",
        "outtmpl": str(dest_dir / "%(id)s.%(ext)s"),
        "ffmpeg_location": str(find_binary("ffmpeg").parent),
        "noplaylist": True,
        "restrictfilenames": True,
        "concurrent_fragment_downloads": 4,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook],
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
    except YtDlpError as exc:
        raise DownloadError(_clean_message(str(exc))) from exc

    downloads = info.get("requested_downloads") or []
    filepath = downloads[0].get("filepath") if downloads else None
    if not filepath or not Path(filepath).exists():
        raise DownloadError("La descarga terminó pero no se encuentra el archivo de video")
    return DownloadedVideo(
        path=Path(filepath),
        title=info.get("title"),
        duration_s=float(info["duration"]) if info.get("duration") else None,
        uploader=info.get("uploader") or info.get("channel"),
        extractor=info.get("extractor_key"),
    )


def _clean_message(message: str) -> str:
    """yt-dlp antepone 'ERROR: ' y códigos de color; se dejan solo las palabras."""
    return message.replace("ERROR: ", "").strip()
