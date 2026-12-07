"""API de maelstream-cloud.

Desarrollo:  uvicorn maelstream_cloud.main:app --reload --port 8800
Docs:        http://localhost:8800/docs
"""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from maelstream_cloud import __version__
from maelstream_cloud.auth.router import router as auth_router
from maelstream_cloud.db import get_db


def create_app() -> FastAPI:
    app = FastAPI(title="MaelStream Cloud", version=__version__)
    app.include_router(auth_router)

    @app.get("/health", tags=["health"])
    def health(db: Session = Depends(get_db)) -> JSONResponse:
        try:
            db.execute(text("SELECT 1"))
            database = "ok"
        except Exception:  # la base de datos no responde
            database = "error"
        ok = database == "ok"
        return JSONResponse(
            status_code=200 if ok else 503,
            content={
                "status": "ok" if ok else "degraded",
                "database": database,
                "version": __version__,
            },
        )

    return app


app = create_app()
