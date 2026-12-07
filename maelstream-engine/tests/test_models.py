import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maelstream_engine.models import (
    Channel,
    ChatMessage,
    Clip,
    Profile,
    Publication,
    SocialAccount,
    Stream,
)
from maelstream_engine.models.enums import (
    ClipStatus,
    Layout,
    Network,
    Platform,
    PublicationStatus,
    StreamSource,
    StreamStatus,
)


def test_defaults(session: Session) -> None:
    profile = Profile(name="Yo")
    stream = Stream(profile=profile, source=StreamSource.VOD)
    session.add(stream)
    session.flush()
    clip = Clip(profile_id=profile.id, stream=stream, start_s=0, end_s=30)
    session.add(clip)
    session.flush()

    assert profile.default_layout is Layout.FACECAM_TOP
    assert profile.auto_mode is False
    assert stream.status is StreamStatus.PENDING
    assert clip.status is ClipStatus.PROPOSED
    assert clip.hashtags == []
    assert clip.duration_s == 30


def test_enum_stored_as_value(session: Session) -> None:
    profile = Profile(name="Yo")
    session.add(Channel(profile=profile, platform=Platform.KICK, handle="x"))
    session.flush()
    raw = session.connection().exec_driver_sql("SELECT platform FROM channels").scalar_one()
    assert raw == "kick"


def test_clip_end_must_be_after_start(session: Session) -> None:
    profile = Profile(name="Yo")
    stream = Stream(profile=profile, source=StreamSource.VOD)
    session.add(stream)
    session.flush()
    session.add(Clip(profile_id=profile.id, stream=stream, start_s=50, end_s=10))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_profile_name_unique(session: Session) -> None:
    session.add_all([Profile(name="Yo"), Profile(name="Yo")])
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_deleting_profile_cascades(session: Session) -> None:
    profile = Profile(name="Yo")
    channel = Channel(profile=profile, platform=Platform.KICK, handle="mi_canal")
    account = SocialAccount(
        profile=profile, network=Network.YOUTUBE, account_name="Mi canal", external_id="UC1"
    )
    stream = Stream(profile=profile, channel=channel, source=StreamSource.VOD)
    stream.chat_messages.append(ChatMessage(t_s=12.5, author="fan", text="JAJAJA"))
    session.add_all([profile, account, stream])
    session.flush()
    clip = Clip(profile_id=profile.id, stream=stream, start_s=10, end_s=40, hashtags=["#gaming"])
    clip.publications.append(
        Publication(social_account=account, status=PublicationStatus.SCHEDULED)
    )
    session.add(clip)
    session.commit()

    session.delete(profile)
    session.commit()

    for model in (Channel, SocialAccount, Stream, ChatMessage, Clip, Publication):
        assert session.scalar(select(func.count()).select_from(model)) == 0, model.__name__


def test_deleting_channel_keeps_streams(session: Session) -> None:
    profile = Profile(name="Yo")
    channel = Channel(profile=profile, platform=Platform.KICK, handle="mi_canal")
    stream = Stream(profile=profile, channel=channel, source=StreamSource.LIVE)
    session.add(stream)
    session.commit()

    session.delete(channel)
    session.commit()
    session.refresh(stream)

    assert stream.channel_id is None
