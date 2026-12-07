"""Carpetas de datos de la aplicación y de cada perfil."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from maelstream_engine.core.config import Settings, get_settings


def ensure_app_dirs(settings: Settings | None = None) -> None:
    """Crea las carpetas base si no existen."""
    s = settings or get_settings()
    for folder in (s.data_dir, s.logs_dir, s.models_dir, s.media_root):
        folder.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class ProfileMedia:
    """Carpetas de media de un perfil: ``media/<profile_id>/{raw,work,clips}``."""

    root: Path

    @property
    def raw(self) -> Path:
        """Streams y VODs completos."""
        return self.root / "raw"

    @property
    def work(self) -> Path:
        """Audio y archivos temporales."""
        return self.root / "work"

    @property
    def clips(self) -> Path:
        """Clips terminados."""
        return self.root / "clips"

    def ensure(self) -> ProfileMedia:
        for folder in (self.raw, self.work, self.clips):
            folder.mkdir(parents=True, exist_ok=True)
        return self


def profile_media(profile_id: int, settings: Settings | None = None) -> ProfileMedia:
    s = settings or get_settings()
    return ProfileMedia(root=s.media_root / str(profile_id))
