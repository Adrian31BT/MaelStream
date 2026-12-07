"""Transcripción con faster-whisper (local), con marcas de tiempo por palabra."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from maelstream_engine.core.config import Settings, get_settings
from maelstream_engine.core.ffmpeg import run_ffmpeg
from maelstream_engine.core.gpu import cuda_device_count
from maelstream_engine.core.logging import get_logger
from maelstream_engine.core.transcript import Transcript, Word

log = get_logger(__name__)

SAMPLE_RATE = 16_000


def extract_audio(source: Path, start_s: float, end_s: float, dest: Path) -> None:
    """Audio del fragmento como WAV mono de 16 kHz, el formato que espera Whisper."""
    run_ffmpeg(
        ["-ss", f"{start_s:.3f}", "-t", f"{end_s - start_s:.3f}", "-i", source,
         "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", dest]
    )  # fmt: skip


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str, compute_type: str, download_root: str) -> Any:
    # Windows sin "modo desarrollador" no permite enlaces simbólicos: la caché funciona igual
    # (solo ocupa algo más) y el aviso de Hugging Face solo confunde.
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from faster_whisper import WhisperModel

    log.info("Cargando modelo Whisper %s (%s, %s)", model_name, device, compute_type)
    return WhisperModel(
        model_name, device=device, compute_type=compute_type, download_root=download_root
    )


def _run_whisper(model: Any, wav: Path, language: str | None) -> Transcript:
    segments, info = model.transcribe(
        str(wav),
        language=language,
        word_timestamps=True,
        vad_filter=True,  # ignora silencios y música: evita "alucinaciones"
        beam_size=5,
        condition_on_previous_text=False,
    )
    words = [
        Word(start=float(w.start), end=float(w.end), text=w.word.strip())
        for segment in segments  # el generador hace aquí el trabajo pesado
        for w in (segment.words or [])
        if w.word.strip()
    ]
    return Transcript(words=words, language=info.language)


def transcribe_range(
    source: Path,
    start_s: float,
    end_s: float,
    *,
    settings: Settings | None = None,
    model_name: str | None = None,
) -> Transcript:
    """Transcribe ``[start_s, end_s]`` del video. Los tiempos salen relativos a ``start_s``.

    Usa la GPU si hay; si falla (drivers, memoria), repite en CPU.
    """
    s = settings or get_settings()
    name = model_name or s.whisper_model
    download_root = str(s.models_dir)
    s.models_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="maelstream-") as tmp:
        wav = Path(tmp) / "audio.wav"
        extract_audio(source, start_s, end_s, wav)

        if cuda_device_count() > 0:
            try:
                model = _load_model(name, "cuda", "float16", download_root)
                return _run_whisper(model, wav, s.whisper_language)
            except Exception as exc:  # noqa: BLE001 — cualquier fallo de GPU → CPU
                log.warning("Whisper en GPU falló (%s); se usa la CPU", exc)
                _load_model.cache_clear()

        model = _load_model(name, "cpu", "int8", download_root)
        return _run_whisper(model, wav, s.whisper_language)
