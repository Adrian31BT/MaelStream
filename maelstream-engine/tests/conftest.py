import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from maelstream_engine.core.bootstrap import bootstrap
from maelstream_engine.core.config import Settings, get_settings
from maelstream_engine.core.db import reset_db_state, session_scope
from maelstream_engine.core.ffmpeg import FFmpegNotFoundError, find_binary


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Cada test usa su propia carpeta de datos y su propia base de datos."""
    data_dir = tmp_path / "data"
    monkeypatch.setenv("MAELSTREAM_DATA_DIR", str(data_dir))
    get_settings.cache_clear()
    reset_db_state()
    yield data_dir
    reset_db_state()
    get_settings.cache_clear()


@pytest.fixture
def settings() -> Settings:
    return bootstrap()


@pytest.fixture
def session(settings: Settings) -> Iterator[Session]:
    with session_scope() as s:
        yield s


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Video de prueba 1920×1080 de 4 s con audio (generado con FFmpeg)."""
    try:
        ffmpeg = find_binary("ffmpeg")
    except FFmpegNotFoundError:
        pytest.skip("FFmpeg no está instalado")
    path = tmp_path_factory.mktemp("media") / "directo de prueba.mp4"  # con espacios a propósito
    subprocess.run(
        [
            str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
        ],
        check=True,
    )  # fmt: skip
    return path
