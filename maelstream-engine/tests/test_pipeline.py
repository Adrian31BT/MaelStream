"""Fase 1 completa con FFmpeg real: importar un video → clip vertical con subtítulos."""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from maelstream_engine.capture import service as capture
from maelstream_engine.capture.downloader import DownloadedVideo, DownloadError
from maelstream_engine.cli import app as cli
from maelstream_engine.core.ffmpeg import FFmpegError, probe
from maelstream_engine.core.transcript import Transcript, Word
from maelstream_engine.detection import service as detection
from maelstream_engine.editing import service as editing
from maelstream_engine.editing.render import RenderSpec, render
from maelstream_engine.editing.subtitles import build_ass
from maelstream_engine.models import Clip, Stream
from maelstream_engine.models.enums import ClipStatus, Layout, StreamStatus
from maelstream_engine.profiles import service as profiles

runner = CliRunner()

FAKE_TRANSCRIPT = Transcript(
    words=[Word(0.2, 0.6, "Hola"), Word(0.7, 1.2, "chicos"), Word(1.3, 2.0, "bienvenidos")],
    language="es",
)


@pytest.fixture
def fake_whisper(monkeypatch: pytest.MonkeyPatch) -> list[tuple[float, float]]:
    """Sustituye a Whisper (descarga modelos): devuelve una transcripción fija."""
    calls: list[tuple[float, float]] = []

    def fake(source: Path, start_s: float, end_s: float, **_: object) -> Transcript:
        calls.append((start_s, end_s))
        return FAKE_TRANSCRIPT

    monkeypatch.setattr(detection, "transcribe_range", fake)
    return calls


# --- Render ----------------------------------------------------------------------------


@pytest.mark.parametrize("layout", list(Layout))
def test_render_outputs_vertical_video_with_audio(
    layout: Layout, sample_video: Path, tmp_path: Path
) -> None:
    ass = tmp_path / "con espacios" / "subs.ass"  # ruta con espacios: debe funcionar
    ass.parent.mkdir()
    ass.write_text(build_ass(FAKE_TRANSCRIPT), encoding="utf-8")
    out = tmp_path / "clip.mp4"

    progress: list[float] = []
    render(
        RenderSpec(sample_video, 1.0, 3.0, layout, out, subtitles_ass=ass),
        on_progress=progress.append,
    )

    info = probe(out)
    assert (info.width, info.height) == (1080, 1920)
    assert info.has_audio
    assert info.video_codec == "h264"
    assert info.duration_s == pytest.approx(2.0, abs=0.25)
    assert progress and progress[-1] == 1.0


def test_render_without_subtitles(sample_video: Path, tmp_path: Path) -> None:
    out = tmp_path / "sub" / "dir" / "clip.mp4"  # crea las carpetas que falten
    render(RenderSpec(sample_video, 0.0, 1.5, Layout.CENTER_CROP, out))
    assert probe(out).height == 1920


def test_render_missing_source_raises(tmp_path: Path) -> None:
    with pytest.raises(FFmpegError):
        render(RenderSpec(tmp_path / "no-existe.mp4", 0, 2, Layout.CENTER_CROP, tmp_path / "o.mp4"))


# --- Captura ---------------------------------------------------------------------------


def test_ingest_local_file(session: Session, sample_video: Path) -> None:
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))

    assert stream.status is StreamStatus.DOWNLOADED
    assert stream.raw_path == str(sample_video.resolve())
    assert stream.duration_s == pytest.approx(4.0, abs=0.2)
    assert stream.title == "directo de prueba"


def test_ingest_quoted_path(session: Session, sample_video: Path) -> None:
    profile = profiles.create_profile(session, "Yo")
    assert capture.ingest(session, profile, f'"{sample_video}"').raw_path


def test_ingest_rejects_missing_and_non_video(session: Session, tmp_path: Path) -> None:
    profile = profiles.create_profile(session, "Yo")
    with pytest.raises(capture.IngestError, match="No existe"):
        capture.ingest(session, profile, str(tmp_path / "nada.mp4"))
    fake = tmp_path / "texto.mp4"
    fake.write_text("esto no es un video")
    with pytest.raises(capture.IngestError, match="no parece un video"):
        capture.ingest(session, profile, str(fake))


def test_ingest_url_downloads_into_profile_raw_dir(
    session: Session, monkeypatch: pytest.MonkeyPatch, sample_video: Path
) -> None:
    profile = profiles.create_profile(session, "Yo")
    seen: dict[str, object] = {}

    def fake_download(url: str, dest_dir: Path, *, on_progress=None) -> DownloadedVideo:
        seen["url"], seen["dest"] = url, dest_dir
        return DownloadedVideo(sample_video, "Mi VOD", 4.0, "yo", "Kick")

    monkeypatch.setattr(capture, "download_vod", fake_download)
    stream = capture.ingest(session, profile, "https://kick.com/yo/videos/abc")

    assert seen["url"] == "https://kick.com/yo/videos/abc"
    assert Path(seen["dest"]).name == "raw"
    assert (stream.title, stream.status) == ("Mi VOD", StreamStatus.DOWNLOADED)
    assert stream.source_url == "https://kick.com/yo/videos/abc"


def test_failed_download_is_recorded(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    profile = profiles.create_profile(session, "Yo")

    def boom(*_: object, **__: object) -> DownloadedVideo:
        raise DownloadError("Video privado")

    monkeypatch.setattr(capture, "download_vod", boom)
    with pytest.raises(DownloadError, match="privado"):
        capture.ingest(session, profile, "https://kick.com/yo/videos/x")

    stream = session.query(Stream).one()
    assert stream.status is StreamStatus.FAILED
    assert "privado" in stream.error


# --- Clips -----------------------------------------------------------------------------


def test_create_clip_end_to_end(
    session: Session, sample_video: Path, fake_whisper: list[tuple[float, float]]
) -> None:
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))

    clip = editing.create_clip(
        session, profile, stream, 1.0, 3.5, layout=Layout.BLUR_BACKGROUND, title="Mi clip"
    )

    assert clip.status is ClipStatus.RENDERED
    assert clip.layout is Layout.BLUR_BACKGROUND
    assert clip.title == "Mi clip"
    assert clip.transcript == "Hola chicos bienvenidos"
    assert fake_whisper == [(1.0, 3.5)]
    out = Path(clip.file_path)
    assert out.parent.name == "clips" and out.name == f"clip_{clip.id}.mp4"
    assert (probe(out).width, probe(out).height) == (1080, 1920)
    assert (out.parent.parent / "work" / f"clip_{clip.id}.ass").is_file()


def test_clip_uses_profile_default_layout(
    session: Session, sample_video: Path, fake_whisper: list[tuple[float, float]]
) -> None:
    profile = profiles.create_profile(session, "Yo")
    profile.default_layout = Layout.CENTER_CROP
    stream = capture.ingest(session, profile, str(sample_video))
    clip = editing.create_clip(session, profile, stream, 0, 2, subtitles=False)
    assert clip.layout is Layout.CENTER_CROP
    assert fake_whisper == []  # sin subtítulos no se transcribe


def test_clip_without_speech_renders_without_subtitles(
    session: Session, sample_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(detection, "transcribe_range", lambda *a, **k: Transcript())
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))
    clip = editing.create_clip(session, profile, stream, 0, 2)
    assert clip.status is ClipStatus.RENDERED
    assert clip.transcript is None


def test_end_is_trimmed_to_video_duration(
    session: Session, sample_video: Path, fake_whisper: list[tuple[float, float]]
) -> None:
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))
    clip = editing.create_clip(session, profile, stream, 2.0, 60.0, subtitles=False)
    assert clip.end_s == pytest.approx(stream.duration_s)


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (-1, 5, "negativo"),
        (3, 2, "posterior"),
        (1, 1.2, "corto"),
        (0, 700, "largo"),
        (50, 60, "fuera del video"),
    ],
)
def test_invalid_ranges_rejected_before_creating_anything(
    session: Session, sample_video: Path, start: float, end: float, message: str
) -> None:
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))
    with pytest.raises(editing.ClipError, match=message):
        editing.create_clip(session, profile, stream, start, end, subtitles=False)
    assert session.query(Clip).count() == 0


def test_failed_render_marks_clip_failed(
    session: Session, sample_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: object, **__: object) -> Transcript:
        raise RuntimeError("Whisper se cayó")

    monkeypatch.setattr(detection, "transcribe_range", boom)
    profile = profiles.create_profile(session, "Yo")
    stream = capture.ingest(session, profile, str(sample_video))

    with pytest.raises(RuntimeError):
        editing.create_clip(session, profile, stream, 0, 2)
    assert session.query(Clip).one().status is ClipStatus.FAILED


# --- CLI -------------------------------------------------------------------------------


def test_cli_clip_from_file(sample_video: Path, fake_whisper: list[tuple[float, float]]) -> None:
    runner.invoke(cli, ["profile", "create", "Yo"])
    result = runner.invoke(
        cli,
        ["clip", str(sample_video), "--start", "0:01", "--end", "0:03", "--layout", "center_crop"],
    )
    assert result.exit_code == 0, result.output
    assert "Clip #1 listo" in result.output
    assert "Hola chicos bienvenidos" in result.output

    listing = runner.invoke(cli, ["stream", "list"])
    assert "directo de prueba" in listing.output

    # Segundo clip del mismo stream, por id
    again = runner.invoke(cli, ["clip", "1", "--start", "0", "--end", "2", "--no-subs"])
    assert again.exit_code == 0, again.output
    assert "Clip #2 listo" in again.output


def test_cli_clip_errors_are_friendly(sample_video: Path) -> None:
    runner.invoke(cli, ["profile", "create", "Yo"])
    bad_time = runner.invoke(cli, ["clip", str(sample_video), "--start", "xx", "--end", "5"])
    assert bad_time.exit_code == 1 and "Tiempo no válido" in bad_time.output

    bad_range = runner.invoke(cli, ["clip", str(sample_video), "--start", "3", "--end", "2"])
    assert bad_range.exit_code == 1 and "posterior" in bad_range.output

    no_stream = runner.invoke(cli, ["clip", "99", "--start", "0", "--end", "5"])
    assert no_stream.exit_code == 1 and "No existe el stream #99" in no_stream.output


def test_cli_requires_profile_choice_when_ambiguous(sample_video: Path) -> None:
    runner.invoke(cli, ["profile", "create", "A"])
    runner.invoke(cli, ["profile", "create", "B"])
    result = runner.invoke(cli, ["clip", str(sample_video), "--start", "0", "--end", "2"])
    assert result.exit_code == 1 and "--profile" in result.output


def test_cli_doctor_runs() -> None:
    result = runner.invoke(cli, ["doctor"])
    assert "FFmpeg" in result.output and "Python" in result.output
