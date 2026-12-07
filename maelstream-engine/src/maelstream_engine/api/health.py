from fastapi import APIRouter

from maelstream_engine import __version__

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """La app de escritorio lo usa para saber si el engine ya arrancó."""
    return {"status": "ok", "version": __version__}
