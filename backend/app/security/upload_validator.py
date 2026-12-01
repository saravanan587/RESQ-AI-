"""Secure file upload validation, magic-byte inspection, sanitization, and safe path resolution."""

import hashlib
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

import cv2
from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.config import get_settings

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

ALLOWED_IMAGE_MIMES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/bmp",
    "application/octet-stream",  # Verified further via PIL & magic bytes
}
ALLOWED_VIDEO_MIMES = {
    "video/mp4",
    "video/x-msvideo",
    "video/quicktime",
    "video/x-matroska",
    "video/webm",
    "application/octet-stream",
}

SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class ValidatedUpload:
    file_id: str
    original_filename: str
    stored_filename: str
    stored_path: Path
    content_type: str
    media_kind: str
    file_size_bytes: int
    sha256_hash: str


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from user-supplied filenames."""
    base = os.path.basename(filename or "upload.bin")
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned[:100] if cleaned else "upload"


def resolve_safe_path(base_dir: Path, filename: str) -> Path:
    """Prevent path traversal by ensuring target path resolves strictly inside base_dir."""
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )
    resolved_base = base_dir.resolve()
    resolved_target = (resolved_base / safe_name).resolve()
    if resolved_base not in resolved_target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal attempt rejected.",
        )
    return resolved_target


def _verify_image_magic_and_integrity(raw_bytes: bytes, file_path: Path) -> Tuple[int, int]:
    """Validate image magic bytes and decode integrity via Pillow."""
    if len(raw_bytes) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image is empty or truncated.",
        )
    is_jpeg = raw_bytes[:3] == b"\xff\xd8\xff"
    is_png = raw_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    is_webp = raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    is_bmp = raw_bytes[:2] == b"BM"
    if not (is_jpeg or is_png or is_webp or is_bmp):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported or spoofed image file signature.",
        )
    try:
        with Image.open(file_path) as img:
            img.verify()
        with Image.open(file_path) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unreadable image file.",
        ) from exc

    if width < 16 or height < 16:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image dimensions are too small for analysis (minimum 16x16).",
        )
    return width, height


def _verify_video_magic_and_integrity(raw_bytes: bytes, file_path: Path) -> None:
    """Validate video container header and verify OpenCV can read at least one frame."""
    if len(raw_bytes) < 16:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded video is empty or truncated.",
        )
    is_mp4_mov = b"ftyp" in raw_bytes[4:16]
    is_avi = raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"AVI "
    is_ebml = raw_bytes[:4] == b"\x1a\x45\xdf\xa3"  # mkv / webm
    if not (is_mp4_mov or is_avi or is_ebml):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported or spoofed video file signature.",
        )
    cap = cv2.VideoCapture(str(file_path))
    try:
        if not cap.isOpened():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Corrupted or unsupported video stream.",
            )
        ret, frame = cap.read()
        if not ret or frame is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Video contains no readable frames.",
            )
    finally:
        cap.release()


async def validate_and_store_upload(
    upload: UploadFile,
    expected_kind: str,
    target_dir: Path | None = None,
) -> ValidatedUpload:
    """
    Securely validate an uploaded image or video and write it with a UUID filename.

    expected_kind: 'image' or 'video'
    """
    settings = get_settings()
    settings.ensure_directories()
    dest_dir = target_dir or settings.upload_dir

    if not upload.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing filename in upload.",
        )

    ext = Path(upload.filename).suffix.lower()
    content_type = (upload.content_type or "application/octet-stream").lower()

    if expected_kind == "image":
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}",
            )
        if content_type not in ALLOWED_IMAGE_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image MIME type '{content_type}'.",
            )
        max_bytes = settings.max_image_bytes
    elif expected_kind == "video":
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported video extension '{ext}'. Allowed: {sorted(ALLOWED_VIDEO_EXTENSIONS)}",
            )
        if content_type not in ALLOWED_VIDEO_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported video MIME type '{content_type}'.",
            )
        max_bytes = settings.max_video_bytes
    else:
        raise ValueError(f"Unsupported expected_kind: {expected_kind}")

    # Stream read with hard size cutoff to prevent memory exhaustion
    chunks = []
    total_bytes = 0
    chunk_size = 1024 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {limit_mb} MB.",
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if total_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file upload rejected.",
        )

    file_id = str(uuid.uuid4())
    stored_filename = f"{file_id}{ext}"
    stored_path = resolve_safe_path(dest_dir, stored_filename)
    stored_path.write_bytes(raw_bytes)

    try:
        if expected_kind == "image":
            _verify_image_magic_and_integrity(raw_bytes, stored_path)
        else:
            _verify_video_magic_and_integrity(raw_bytes, stored_path)
    except Exception:
        # Clean up rejected file immediately
        stored_path.unlink(missing_ok=True)
        raise

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return ValidatedUpload(
        file_id=file_id,
        original_filename=sanitize_filename(upload.filename),
        stored_filename=stored_filename,
        stored_path=stored_path,
        content_type=content_type,
        media_kind=expected_kind,
        file_size_bytes=total_bytes,
        sha256_hash=sha256_hash,
    )
