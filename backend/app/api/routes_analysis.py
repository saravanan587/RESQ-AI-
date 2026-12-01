"""Image, video, batch, and demonstration analysis endpoints + safe media file serving."""

import json
import shutil
import uuid
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.agents.orchestrator import run_disaster_orchestrator
from app.config import get_settings
from app.cv.metadata import extract_camera_metadata
from app.db.repository import (
    create_pending_session,
    get_latest_session_id,
    get_session_detail,
    list_sessions,
    save_uploaded_file_metadata,
)
from app.schemas.models import AnalysisSessionSummary, CameraMetadata, SourceType
from app.security.upload_validator import resolve_safe_path, validate_and_store_upload
from app.services.demo_data import ensure_sample_assets

router = APIRouter(prefix="/api", tags=["analysis"])


def _merge_metadata_overrides(
    base: CameraMetadata,
    latitude: Optional[float],
    longitude: Optional[float],
    altitude_m: Optional[float],
    gimbal_pitch_deg: Optional[float],
    yaw_deg: Optional[float],
    focal_length_mm: Optional[float],
    sensor_width_mm: Optional[float],
    hfov_deg: Optional[float],
) -> CameraMetadata:
    updates = {}
    if latitude is not None:
        updates["latitude"] = latitude
    if longitude is not None:
        updates["longitude"] = longitude
    if altitude_m is not None:
        updates["altitude_m"] = altitude_m
    if gimbal_pitch_deg is not None:
        updates["gimbal_pitch_deg"] = gimbal_pitch_deg
    if yaw_deg is not None:
        updates["yaw_deg"] = yaw_deg
    if focal_length_mm is not None:
        updates["focal_length_mm"] = focal_length_mm
    if sensor_width_mm is not None:
        updates["sensor_width_mm"] = sensor_width_mm
    if hfov_deg is not None:
        updates["hfov_deg"] = hfov_deg
    if updates and (updates.get("latitude", base.latitude) is not None and updates.get("longitude", base.longitude) is not None):
        updates["source"] = "user_metadata"
        updates["is_simulated"] = False
    return base.model_copy(update=updates)


@router.post("/analyze/image", response_model=AnalysisSessionSummary)
async def analyze_image(
    file: UploadFile = File(...),
    after_file: Optional[UploadFile] = File(default=None),
    source_type: SourceType = Form(default=SourceType.DRONE_IMAGE),
    label: Optional[str] = Form(default=None),
    metadata_json: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None, ge=-90.0, le=90.0),
    longitude: Optional[float] = Form(default=None, ge=-180.0, le=180.0),
    altitude_m: Optional[float] = Form(default=None, gt=0.0, le=50000.0),
    gimbal_pitch_deg: Optional[float] = Form(default=None, ge=-90.0, le=90.0),
    yaw_deg: Optional[float] = Form(default=None, ge=-360.0, le=360.0),
    focal_length_mm: Optional[float] = Form(default=None, gt=0.0, le=2000.0),
    sensor_width_mm: Optional[float] = Form(default=None, gt=0.0, le=100.0),
    hfov_deg: Optional[float] = Form(default=None, gt=1.0, le=170.0),
):
    """Analyze a single satellite/drone image or a before-and-after image pair."""
    session_id = str(uuid.uuid4())
    validated_primary = await validate_and_store_upload(file, expected_kind="image")
    effective_label = label or validated_primary.original_filename
    create_pending_session(session_id, source_type, effective_label, is_demo_data=False)
    save_uploaded_file_metadata(
        file_id=validated_primary.file_id,
        session_id=session_id,
        original_filename=validated_primary.original_filename,
        stored_filename=validated_primary.stored_filename,
        stored_path=str(validated_primary.stored_path),
        content_type=validated_primary.content_type,
        media_kind="image",
        file_size_bytes=validated_primary.file_size_bytes,
        sha256_hash=validated_primary.sha256_hash,
    )

    after_path = None
    after_url = None
    effective_type = source_type
    if after_file is not None and after_file.filename:
        validated_after = await validate_and_store_upload(after_file, expected_kind="image")
        save_uploaded_file_metadata(
            file_id=validated_after.file_id,
            session_id=session_id,
            original_filename=validated_after.original_filename,
            stored_filename=validated_after.stored_filename,
            stored_path=str(validated_after.stored_path),
            content_type=validated_after.content_type,
            media_kind="image",
            file_size_bytes=validated_after.file_size_bytes,
            sha256_hash=validated_after.sha256_hash,
        )
        after_path = validated_after.stored_path
        after_url = f"/api/files/uploads/{validated_after.stored_filename}"
        effective_type = SourceType.BEFORE_AFTER_PAIR

    meta_target = after_path or validated_primary.stored_path
    cam_meta = extract_camera_metadata(meta_target, override_json=metadata_json)
    cam_meta = _merge_metadata_overrides(
        cam_meta,
        latitude,
        longitude,
        altitude_m,
        gimbal_pitch_deg,
        yaw_deg,
        focal_length_mm,
        sensor_width_mm,
        hfov_deg,
    )

    return run_disaster_orchestrator(
        session_id=session_id,
        file_id=validated_primary.file_id,
        source_type=effective_type,
        label=label or validated_primary.original_filename,
        input_path=validated_primary.stored_path,
        after_path=after_path,
        source_filename=validated_primary.original_filename,
        camera_metadata=cam_meta,
        is_demo_data=False,
        original_file_url=f"/api/files/uploads/{validated_primary.stored_filename}",
        after_file_url=after_url,
    )


@router.post("/analyze/video", response_model=AnalysisSessionSummary)
async def analyze_video(
    file: UploadFile = File(...),
    label: Optional[str] = Form(default=None),
    metadata_json: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None, ge=-90.0, le=90.0),
    longitude: Optional[float] = Form(default=None, ge=-180.0, le=180.0),
    altitude_m: Optional[float] = Form(default=None, gt=0.0, le=50000.0),
    gimbal_pitch_deg: Optional[float] = Form(default=None, ge=-90.0, le=90.0),
    yaw_deg: Optional[float] = Form(default=None, ge=-360.0, le=360.0),
):
    """Analyze a drone video stream with sampled YOLO detection and annotated video output."""
    session_id = str(uuid.uuid4())
    validated = await validate_and_store_upload(file, expected_kind="video")
    create_pending_session(
        session_id, SourceType.DRONE_VIDEO, label or validated.original_filename, is_demo_data=False
    )
    save_uploaded_file_metadata(
        file_id=validated.file_id,
        session_id=session_id,
        original_filename=validated.original_filename,
        stored_filename=validated.stored_filename,
        stored_path=str(validated.stored_path),
        content_type=validated.content_type,
        media_kind="video",
        file_size_bytes=validated.file_size_bytes,
        sha256_hash=validated.sha256_hash,
    )

    base_meta = CameraMetadata(source="none", is_simulated=False)
    if metadata_json:
        try:
            parsed = json.loads(metadata_json)
            if isinstance(parsed, dict):
                base_meta = CameraMetadata(**parsed)
        except Exception:
            pass
    cam_meta = _merge_metadata_overrides(
        base_meta,
        latitude,
        longitude,
        altitude_m,
        gimbal_pitch_deg,
        yaw_deg,
        None,
        None,
        None,
    )

    return run_disaster_orchestrator(
        session_id=session_id,
        file_id=validated.file_id,
        source_type=SourceType.DRONE_VIDEO,
        label=label or validated.original_filename,
        input_path=validated.stored_path,
        source_filename=validated.original_filename,
        camera_metadata=cam_meta,
        is_demo_data=False,
        original_file_url=f"/api/files/uploads/{validated.stored_filename}",
    )


@router.post("/analyze/batch", response_model=List[AnalysisSessionSummary])
async def analyze_batch(
    files: List[UploadFile] = File(...),
    source_type: SourceType = Form(default=SourceType.DRONE_IMAGE),
    metadata_json: Optional[str] = Form(default=None),
):
    """Analyze multiple uploaded disaster images sequentially through the 5-agent pipeline."""
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided.")
    if len(files) > settings.max_batch_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch exceeds maximum of {settings.max_batch_files} files.",
        )

    results: List[AnalysisSessionSummary] = []
    for upload in files:
        session_id = str(uuid.uuid4())
        validated = await validate_and_store_upload(upload, expected_kind="image")
        create_pending_session(
            session_id, source_type, validated.original_filename, is_demo_data=False
        )
        save_uploaded_file_metadata(
            file_id=validated.file_id,
            session_id=session_id,
            original_filename=validated.original_filename,
            stored_filename=validated.stored_filename,
            stored_path=str(validated.stored_path),
            content_type=validated.content_type,
            media_kind="image",
            file_size_bytes=validated.file_size_bytes,
            sha256_hash=validated.sha256_hash,
        )
        cam_meta = extract_camera_metadata(validated.stored_path, override_json=metadata_json)
        summary = run_disaster_orchestrator(
            session_id=session_id,
            file_id=validated.file_id,
            source_type=source_type,
            label=validated.original_filename,
            input_path=validated.stored_path,
            source_filename=validated.original_filename,
            camera_metadata=cam_meta,
            is_demo_data=False,
            original_file_url=f"/api/files/uploads/{validated.stored_filename}",
        )
        results.append(summary)
    return results


@router.post("/analyze/demo", response_model=AnalysisSessionSummary)
def run_demo_analysis(scenario: str = Query(default="flood_pair", pattern="^(flood_pair|street_rescue)$")):
    """
    Execute the complete 5-agent pipeline on clearly labeled demonstration data
    with simulated UAV telemetry.
    """
    settings = get_settings()
    settings.ensure_directories()
    assets = ensure_sample_assets()
    session_id = str(uuid.uuid4())
    file_id = str(uuid.uuid4())

    meta_text = assets["metadata"].read_text(encoding="utf-8")

    if scenario == "street_rescue":
        src = assets["street"]
        dest_name = f"{file_id}_demo_street.jpg"
        shutil.copyfile(src, settings.upload_dir / dest_name)
        cam_meta = extract_camera_metadata(src, override_json=meta_text)
        return run_disaster_orchestrator(
            session_id=session_id,
            file_id=file_id,
            source_type=SourceType.DRONE_IMAGE,
            label="DEMO: Urban Rescue Street Scene (Simulated UAV GPS)",
            input_path=settings.upload_dir / dest_name,
            source_filename="demo_rescue_street.jpg",
            camera_metadata=cam_meta,
            is_demo_data=True,
            original_file_url=f"/api/files/uploads/{dest_name}",
        )

    before_src = assets["before"]
    after_src = assets["after"]
    before_name = f"{file_id}_demo_before.jpg"
    after_name = f"{file_id}_demo_after.jpg"
    shutil.copyfile(before_src, settings.upload_dir / before_name)
    shutil.copyfile(after_src, settings.upload_dir / after_name)
    cam_meta = extract_camera_metadata(after_src, override_json=meta_text)

    return run_disaster_orchestrator(
        session_id=session_id,
        file_id=file_id,
        source_type=SourceType.BEFORE_AFTER_PAIR,
        label="DEMO: Coastal Flood Corridor Before/After (Simulated Telemetry)",
        input_path=settings.upload_dir / before_name,
        after_path=settings.upload_dir / after_name,
        source_filename="demo_flood_after.jpg",
        camera_metadata=cam_meta,
        is_demo_data=True,
        original_file_url=f"/api/files/uploads/{before_name}",
        after_file_url=f"/api/files/uploads/{after_name}",
    )


@router.get("/sessions", response_model=List[AnalysisSessionSummary])
def get_sessions(limit: int = Query(default=25, ge=1, le=100)):
    """List recent analysis sessions."""
    return list_sessions(limit=limit)


@router.get("/sessions/{session_id}", response_model=AnalysisSessionSummary)
def get_session(session_id: str):
    """Fetch complete details for a specific analysis session."""
    detail = get_session_detail(session_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return detail


@router.get("/sessions/latest/detail", response_model=Optional[AnalysisSessionSummary])
def get_latest_session():
    """Fetch the most recent analysis session or null if none exist."""
    latest_id = get_latest_session_id()
    if not latest_id:
        return None
    return get_session_detail(latest_id)


@router.get("/files/uploads/{filename}")
def serve_upload_file(filename: str):
    """Serve a validated uploaded artifact safely."""
    settings = get_settings()
    path = resolve_safe_path(settings.upload_dir, filename)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return FileResponse(path)


@router.get("/files/outputs/{filename}")
def serve_output_file(filename: str):
    """Serve an annotated image or video safely."""
    settings = get_settings()
    path = resolve_safe_path(settings.output_dir, filename)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return FileResponse(path)
