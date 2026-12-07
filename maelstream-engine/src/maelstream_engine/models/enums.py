"""Valores permitidos de los campos de estado y tipo."""

from enum import StrEnum


class Platform(StrEnum):
    """Plataforma de origen del stream."""

    KICK = "kick"
    TWITCH = "twitch"
    YOUTUBE = "youtube"


class Network(StrEnum):
    """Red social de destino."""

    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    TIKTOK = "tiktok"


class Layout(StrEnum):
    FACECAM_TOP = "facecam_top"
    CENTER_CROP = "center_crop"
    BLUR_BACKGROUND = "blur_background"


class AccountStatus(StrEnum):
    CONNECTED = "connected"
    EXPIRED = "expired"
    REVOKED = "revoked"


class StreamSource(StrEnum):
    LIVE = "live"
    VOD = "vod"


class StreamStatus(StrEnum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    DETECTING = "detecting"
    READY = "ready"
    FAILED = "failed"


class ChatKind(StrEnum):
    MESSAGE = "message"
    SUB = "sub"
    DONATION = "donation"
    RAID = "raid"


class ClipStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    RENDERING = "rendering"
    RENDERED = "rendered"
    FAILED = "failed"


class PublicationStatus(StrEnum):
    SCHEDULED = "scheduled"
    UPLOADING = "uploading"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(StrEnum):
    INGEST_STREAM = "ingest_stream"
    DETECT_MOMENTS = "detect_moments"
    RENDER_CLIP = "render_clip"
    PUBLISH_CLIP = "publish_clip"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
