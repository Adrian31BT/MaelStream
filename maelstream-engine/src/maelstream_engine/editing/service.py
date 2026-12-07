"""Crear un clip vertical a partir de un tramo de un stream."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy.orm import Session

from maelstream_engine.core.logging import get_logger
from maelstream_engine.core.paths import profile_media
from maelstream_engine.detection import service as detection
from maelstream_engine.editing.reframe import FacecamRegion
from maelstream_engine.editing.render import RenderSpec, render
from maelstream_engine.editing.subtitles import build_ass
from maelstream_engine.models import Clip, Profile, Stream
from maelstream_engine.models.enums import ClipStatus, Layout

log = get_logger(__name__)

MIN_CLIP_S = 1.0
MAX_CLIP_S = 600.0  # 10 minutos: el máximo habitual de TikTok / Reels

# (etapa, fracción 0.0–1.0 dentro de esa etapa)
ProgressCallback = Callable[[str, float], None]


class ClipError(Exception):
    pass


def validate_range(stream: Stream, start_s: float, end_s: float) -> None:
    if not stream.raw_path or not Path(stream.raw_path).is_file():
        raise ClipError(f"El video del stream {stream.id} no está disponible en el disco")
    if start_s < 0:
        raise ClipError("El inicio no puede ser negativo")
    if end_s <= start_s:
        raise ClipError("El final debe ser posterior al inicio")
    length = end_s - start_s
    if length < MIN_CLIP_S:
        raise ClipError(f"El clip es demasiado corto (mínimo {MIN_CLIP_S:.0f} s)")
    if length > MAX_CLIP_S:
        raise ClipError(f"El clip es demasiado largo (máximo {MAX_CLIP_S / 60:.0f} minutos)")
    if stream.duration_s and start_s >= stream.duration_s:
        raise ClipError(f"El inicio está fuera del video (dura {stream.duration_s:.0f} s)")


def create_clip(
    session: Session,
    profile: Profile,
    stream: Stream,
    start_s: float,
    end_s: float,
    *,
    layout: Layout | None = None,
    subtitles: bool = True,
    title: str | None = None,
    facecam: FacecamRegion | None = None,
    on_progress: ProgressCallback | None = None,
) -> Clip:
    """Transcribe (opcional), reencuadra, pone subtítulos y deja el MP4 en la carpeta del perfil."""
    validate_range(stream, start_s, end_s)
    # Si el video es más corto de lo indicado, se recorta el final en vez de fallar
    if stream.duration_s:
        end_s = min(end_s, stream.duration_s)
        if end_s - start_s < MIN_CLIP_S:
            raise ClipError("Después de ajustar al final del video, el clip queda demasiado corto")

    clip = Clip(
        profile_id=profile.id,
        stream_id=stream.id,
        start_s=start_s,
        end_s=end_s,
        layout=layout or profile.default_layout,
        title=title,
        status=ClipStatus.RENDERING,
    )
    session.add(clip)
    session.flush()  # necesita el id para los nombres de archivo

    media = profile_media(profile.id).ensure()
    report = on_progress or (lambda stage, fraction: None)
    try:
        ass_path: Path | None = None
        if subtitles:
            report("transcribiendo", 0.0)
            transcript = detection.transcribe_range(Path(stream.raw_path), start_s, end_s)
            clip.transcript = transcript.text or None
            report("transcribiendo", 1.0)
            if transcript:
                ass_path = media.work / f"clip_{clip.id}.ass"
                ass_path.write_text(build_ass(transcript), encoding="utf-8")
            else:
                log.info("Clip %s: no se detectó voz, se renderiza sin subtítulos", clip.id)

        output = media.clips / f"clip_{clip.id}.mp4"
        render(
            RenderSpec(
                source=Path(stream.raw_path),
                start_s=start_s,
                end_s=end_s,
                layout=clip.layout,
                output=output,
                subtitles_ass=ass_path,
                facecam=facecam,
            ),
            on_progress=lambda fraction: report("renderizando", fraction),
        )
    except Exception as exc:
        clip.status = ClipStatus.FAILED
        session.commit()  # que quede registrado el fallo
        log.error("Clip %s falló: %s", clip.id, exc)
        raise

    clip.file_path = str(output)
    clip.status = ClipStatus.RENDERED
    session.flush()
    return clip
