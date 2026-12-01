"""FastAPI application entrypoint with secure CORS, sanitized error handling, lifespan preload, and SPA static serving."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_analysis import router as analysis_router
from app.api.routes_health import router as health_router
from app.api.routes_intelligence import router as intelligence_router
from app.api.routes_reports import router as reports_router
from app.api.routes_resources import router as resources_router
from app.api.routes_settings import router as settings_router
from app.config import get_settings
from app.cv.detector import YOLODetector
from app.db.database import init_db

logger = logging.getLogger("resq_ai")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema, directories, and singleton YOLO model once on startup."""
    settings = get_settings()
    settings.ensure_directories()
    init_db(settings.database_path)
    if settings.enable_model_preload:
        YOLODetector.get_instance().ensure_loaded()
    yield


def create_app() -> FastAPI:
    """Application factory for RESQ-AI backend."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Agentic AI-Powered Disaster Assessment and Emergency Response System",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(Exception)
    async def sanitized_exception_handler(_request: Request, exc: Exception):
        """Prevent leaking internal stack traces to clients."""
        logger.exception("Unhandled error in RESQ-AI API: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal processing error occurred. Please check input format and try again."},
        )

    app.include_router(health_router)
    app.include_router(analysis_router)
    app.include_router(intelligence_router)
    app.include_router(resources_router)
    app.include_router(reports_router)
    app.include_router(settings_router)

    # Serve production React build when present (Google Cloud Run single-service deployment)
    dist_dir = settings.frontend_dist_dir
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (dist_dir / full_path).resolve()
            if (
                full_path
                and dist_dir.resolve() in candidate.parents
                and candidate.is_file()
            ):
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
