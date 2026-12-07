import pytest
from sqlalchemy.orm import Session

from maelstream_engine.core.config import Settings
from maelstream_engine.core.paths import profile_media
from maelstream_engine.profiles import service


def test_create_profile_creates_media_dirs(session: Session, settings: Settings) -> None:
    profile = service.create_profile(session, "  Mael   Stream ")

    assert profile.id is not None
    assert profile.name == "Mael Stream"
    media = profile_media(profile.id, settings)
    assert media.root == settings.media_root / str(profile.id)
    for folder in (media.raw, media.work, media.clips):
        assert folder.is_dir()


def test_duplicate_profile_rejected(session: Session) -> None:
    service.create_profile(session, "Yo")
    with pytest.raises(service.DuplicateProfileError):
        service.create_profile(session, "Yo")


@pytest.mark.parametrize("name", ["", "   ", "x" * 81])
def test_invalid_names_rejected(session: Session, name: str) -> None:
    with pytest.raises(service.InvalidProfileNameError):
        service.create_profile(session, name)


def test_list_profiles_in_creation_order(session: Session) -> None:
    service.create_profile(session, "B")
    service.create_profile(session, "A")
    assert [p.name for p in service.list_profiles(session)] == ["B", "A"]
