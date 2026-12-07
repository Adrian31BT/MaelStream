"""Captura: traer un video al sistema (por enlace o desde un archivo) y registrarlo."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy.orm import Session

from maelstream_engine.capture.downloader import DownloadError, download_vod
from maelstream_engine.core.ffmpeg import FFmpegError, probe
from maelstream_engine.core.logging import get_logger
from maelstream_engine.core.paths import profile_media
from maelstream_engine.models import Profile, Stream
from maelstream_engine.models.enums import StreamSource, StreamStatus

log = get_logger(__name__)

__all__ = ["DownloadError", "IngestError", "ingest", "is_url"]


class IngestError(Exception):
    pass


def is_url(source: str) -> bool:
    return source.lower().startswith(("http://", "https://"))


def ingest(
    session: Session,
    profile: Profile,
    source: str,
    *,
    on_progress: Callable[[float], None] | None = None,
) -> Stream:
    """Registra un stream a partir de un enlace (se descarga) o de un archivo local.

    Un archivo local no se copia: el stream apunta a él donde está.
    """
    source = source.strip().strip('"')
    if is_url(source):
        return _ingest_url(session, profile, source, on_progress)
    return _ingest_file(session, profile, Path(source))


def _ingest_file(session: Session, profile: Profile, path: Path) -> Stream:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise IngestError(f"No existe el archivo: {path}")
    try:
        info = probe(path)
    except FFmpegError as exc:
        raise IngestError(f"{path.name} no parece un video válido: {exc}") from exc
    if info.width is None:
        raise IngestError(f"{path.name} no contiene video")

    stream = Stream(
        profile_id=profile.id,
        source=StreamSource.VOD,
        title=path.stem,
        duration_s=info.duration_s,
        raw_path=str(path),
        status=StreamStatus.DOWNLOADED,
    )
    session.add(stream)
    session.flush()
    return stream


def _ingest_url(
    session: Session, profile: Profile, url: str, on_progress: Callable[[float], None] | None
) -> Stream:
    stream = Stream(
        profile_id=profile.id,
        source=StreamSource.VOD,
        source_url=url,
        status=StreamStatus.DOWNLOADING,
    )
    session.add(stream)
    session.flush()

    raw_dir = profile_media(profile.id).ensure().raw
    try:
        video = download_vod(url, raw_dir, on_progress=on_progress)
        duration = video.duration_s or probe(video.path).duration_s
    except (DownloadError, FFmpegError) as exc:
        stream.status = StreamStatus.FAILED
        stream.error = str(exc)
        session.commit()  # que quede constancia del fallo aunque la CLI cancele la transacción
        raise DownloadError(str(exc)) from exc

    stream.title = video.title
    stream.duration_s = duration
    stream.raw_path = str(video.path)
    stream.status = StreamStatus.DOWNLOADED
    session.flush()
    log.info("Stream %s descargado: %s", stream.id, video.path)
    return stream
