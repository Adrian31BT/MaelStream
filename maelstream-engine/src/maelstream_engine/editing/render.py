"""Renderizado final: corta, reencuadra a 9:16, quema subtítulos y codifica el MP4."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from maelstream_engine.core.ffmpeg import run_ffmpeg, video_encoder_args
from maelstream_engine.editing.reframe import FacecamRegion, build_layout_filter
from maelstream_engine.models.enums import Layout

OUTPUT_FPS = 30


@dataclass(frozen=True)
class RenderSpec:
    source: Path
    start_s: float
    end_s: float
    layout: Layout
    output: Path
    subtitles_ass: Path | None = None
    facecam: FacecamRegion | None = None

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def render(spec: RenderSpec, *, on_progress: Callable[[float], None] | None = None) -> Path:
    """Genera el clip vertical. Devuelve la ruta del MP4."""
    # FFmpeg se ejecuta desde una carpeta temporal, así que las rutas deben ser absolutas
    source = spec.source.resolve()
    output = spec.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    graph = build_layout_filter(spec.layout, spec.facecam)

    with tempfile.TemporaryDirectory(prefix="maelstream-render-") as tmp:
        workdir = Path(tmp)
        if spec.subtitles_ass is not None:
            # FFmpeg interpreta mal las rutas de Windows dentro de un filtro (C:\... tiene ":" y
            # "\"). Se evita copiando el .ass a una carpeta temporal y usando un nombre simple.
            shutil.copy(spec.subtitles_ass, workdir / "subs.ass")
            graph += f";[vl]ass=subs.ass,fps={OUTPUT_FPS}[v]"
        else:
            graph += f";[vl]fps={OUTPUT_FPS}[v]"

        args = [
            # -ss ANTES de -i: salta rápido al punto y, al recodificar, el corte es exacto
            "-ss", f"{spec.start_s:.3f}", "-t", f"{spec.duration_s:.3f}", "-i", source,
            "-filter_complex", graph,
            "-map", "[v]", "-map", "0:a:0?",
            *video_encoder_args(),
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
            "-movflags", "+faststart",
            output,
        ]  # fmt: skip
        run_ffmpeg(args, cwd=workdir, duration_s=spec.duration_s, on_progress=on_progress)
    return output
