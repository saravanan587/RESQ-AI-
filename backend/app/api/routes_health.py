"""Health, system status, and Sentinel integration readiness endpoints."""

from fastapi import APIRouter

from app.config import get_settings
from app.cv.detector import YOLODetector
from app.db.repository import list_sessions

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check():
    """Cloud Run and load-balancer health endpoint."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
    }


@router.get("/system/info")
def system_info():
    """Return runtime configuration, model status, and integration readiness."""
    settings = get_settings()
    detector = YOLODetector.get_instance()
    sessions = list_sessions(limit=5)
    sentinel_configured = bool(settings.sentinel_client_id and settings.sentinel_client_secret)

    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "limits": {
            "max_image_size_mb": settings.max_image_size_mb,
            "max_video_size_mb": settings.max_video_size_mb,
            "max_batch_files": settings.max_batch_files,
            "video_frame_sample_fps": settings.video_frame_sample_fps,
            "max_image_dimension": settings.max_image_dimension,
        },
        "cv_model": detector.status_info,
        "integrations": {
            "sentinel_1_2": {
                "configured": sentinel_configured,
                "mode": "live_api" if sentinel_configured else "local_multitemporal_upload_only",
                "note": (
                    "Sentinel Hub credentials configured."
                    if sentinel_configured
                    else "No live Sentinel satellite API credentials configured; supporting multi-temporal image uploads and clearly labeled demonstration samples."
                ),
            }
        },
        "recent_session_count": len(sessions),
    }
