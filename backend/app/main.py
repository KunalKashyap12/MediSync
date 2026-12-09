"""FastAPI application entrypoint with CORS and standardized error handling."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth_routes import auth_router
from app.api.routes import router as api_v1_router
from app.config import get_settings
from app.data.repo import MediSyncRepository, get_session_factory
from app.schemas import ErrorResponse
from app.services.network_snapshot import compute_network_snapshot
from app.services.settings_service import SettingsService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def _prewarm_snapshot() -> None:
    try:
        factory = get_session_factory()
        settings = get_settings()
        with factory() as db:
            eff = SettingsService(db, settings).get_effective_settings()
            compute_network_snapshot(MediSyncRepository(db), eff)
    except Exception:
        logging.getLogger(__name__).exception("Background snapshot pre-warm failed")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Seed SQLite and pre-warm snapshot in background without blocking port binding."""
    get_session_factory()
    threading.Thread(target=_prewarm_snapshot, daemon=True).start()
    yield


def create_app() -> FastAPI:
    """Build configured FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_req: Request, exc: HTTPException) -> JSONResponse:
        err = ErrorResponse(
            error="HTTPException",
            detail=str(exc.detail),
            code=exc.status_code,
        )
        return JSONResponse(status_code=exc.status_code, content=err.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _req: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = [
            {
                "loc": error.get("loc"),
                "msg": error.get("msg"),
                "type": error.get("type"),
            }
            for error in exc.errors()
        ]
        err = ErrorResponse(
            error="ValidationError",
            detail=str(safe_errors),
            code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=err.model_dump(),
        )

    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok", "mode": "SIMULATED"}

    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(api_v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
