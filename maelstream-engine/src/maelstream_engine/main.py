"""API local del engine.

Desarrollo:  uvicorn maelstream_engine.main:app --reload --port 8765
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from maelstream_engine import __version__
from maelstream_engine.api import health
from maelstream_engine.core.bootstrap import bootstrap


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    bootstrap()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="MaelStream Engine", version=__version__, lifespan=lifespan)
    app.include_router(health.router)
    return app


app = create_app()
