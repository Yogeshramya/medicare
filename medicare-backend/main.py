"""MediCare Smart Medicine Reminder API & Web Application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from config import ConfigurationError, get_settings
from database import DatabaseUnavailableError, mongo_manager
from routers import auth, dashboard, health_records, medicines, patients, reports, schedule, settings as settings_router, stock
from services.auth_service import AuthError
from services.patient_service import ConflictError, NotFoundError
from utils.logger import get_logger

logger = get_logger("medicare.api")
WEB_DIR = Path(__file__).resolve().parents[1] / "medicare-web"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Validate configuration and initialize MongoDB pool on server startup."""
    cfg = get_settings()
    cfg.validate_required_for_runtime()
    mongo_manager.connect()
    try:
        yield
    finally:
        mongo_manager.close()


def create_app(use_lifespan: bool = True) -> FastAPI:
    """Create and configure the MediCare FastAPI application."""
    cfg = get_settings()
    app = FastAPI(
        title="MediCare – Smart Medicine Reminder API",
        version="1.0.0",
        description=(
            "Web Application & REST API backed by MongoDB (medicare_db) for MediCare. "
            "Not a substitute for licensed medical guidance."
        ),
        lifespan=lifespan if use_lifespan else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AuthError)
    async def handle_auth_error(_: Request, exc: AuthError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(NotFoundError)
    async def handle_not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def handle_conflict(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def handle_value_error(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})

    @app.exception_handler(ConfigurationError)
    async def handle_config_error(_: Request, exc: ConfigurationError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)})

    @app.exception_handler(DatabaseUnavailableError)
    async def handle_db_unavailable(_: Request, exc: DatabaseUnavailableError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)})

    @app.exception_handler(PyMongoError)
    async def handle_pymongo_error(_: Request, exc: PyMongoError) -> JSONResponse:
        logger.error("Database operation failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database temporarily unavailable. Please try again."},
        )

    @app.get("/health", tags=["System"])
    def health_check() -> dict[str, str]:
        db_ok = mongo_manager.ping()
        return {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
            "app": cfg.app_name,
        }

    app.include_router(auth.router)
    app.include_router(patients.router)
    app.include_router(medicines.router)
    app.include_router(schedule.router)
    app.include_router(dashboard.router)
    app.include_router(stock.router)
    app.include_router(health_records.router)
    app.include_router(reports.router)
    app.include_router(settings_router.router)

    if WEB_DIR.exists():
        src_dir = WEB_DIR / "src"
        if src_dir.exists():
            app.mount("/src", StaticFiles(directory=str(src_dir)), name="web-src")

        @app.get("/manifest.webmanifest", include_in_schema=False)
        def web_manifest() -> FileResponse:
            return FileResponse(WEB_DIR / "manifest.webmanifest", media_type="application/manifest+json")

        @app.get("/sw.js", include_in_schema=False)
        def service_worker() -> FileResponse:
            return FileResponse(WEB_DIR / "sw.js", media_type="application/javascript")

        @app.get("/", include_in_schema=False)
        def web_index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html", media_type="text/html")

    return app


app = create_app(use_lifespan=True)


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    try:
        cfg.validate_required_for_runtime()
    except ConfigurationError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc

    uvicorn.run("main:app", host=cfg.api_host, port=cfg.api_port, reload=cfg.debug)
