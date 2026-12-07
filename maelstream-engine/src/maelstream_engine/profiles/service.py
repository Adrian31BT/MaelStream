"""Lógica de perfiles."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from maelstream_engine.core.config import Settings
from maelstream_engine.core.paths import profile_media
from maelstream_engine.models import Profile


class ProfileError(Exception):
    pass


class DuplicateProfileError(ProfileError):
    def __init__(self, name: str) -> None:
        super().__init__(f"Ya existe un perfil llamado {name!r}")
        self.name = name


class InvalidProfileNameError(ProfileError):
    pass


MAX_NAME_LENGTH = 80


def _clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not cleaned:
        raise InvalidProfileNameError("El nombre del perfil no puede estar vacío")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidProfileNameError(
            f"El nombre del perfil no puede tener más de {MAX_NAME_LENGTH} caracteres"
        )
    return cleaned


def create_profile(session: Session, name: str, *, settings: Settings | None = None) -> Profile:
    """Crea el perfil y sus carpetas de media."""
    cleaned = _clean_name(name)
    if session.scalar(select(Profile.id).where(Profile.name == cleaned)) is not None:
        raise DuplicateProfileError(cleaned)

    profile = Profile(name=cleaned)
    session.add(profile)
    session.flush()  # asigna el id
    profile_media(profile.id, settings).ensure()
    return profile


def list_profiles(session: Session) -> list[Profile]:
    return list(session.scalars(select(Profile).order_by(Profile.id)))


def get_profile(session: Session, profile_id: int) -> Profile | None:
    return session.get(Profile, profile_id)


def resolve_profile(session: Session, profile_id: int | None = None) -> Profile:
    """El perfil indicado; o, si no se indica, el único que existe."""
    if profile_id is not None:
        profile = get_profile(session, profile_id)
        if profile is None:
            raise ProfileError(f"No existe el perfil #{profile_id}")
        return profile
    profiles = list_profiles(session)
    if not profiles:
        raise ProfileError('No hay perfiles. Crea uno con: maelstream profile create "Nombre"')
    if len(profiles) > 1:
        names = ", ".join(f"#{p.id} {p.name}" for p in profiles)
        raise ProfileError(f"Hay varios perfiles ({names}). Indica uno con --profile")
    return profiles[0]
