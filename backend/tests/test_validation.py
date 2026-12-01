"""Security & input validation tests for image/video uploads and path traversal."""

import io
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.security.upload_validator import (
    resolve_safe_path,
    sanitize_filename,
    validate_and_store_upload,
)


def _make_png_bytes(width: int = 128, height: int = 128) -> bytes:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = (40, 120, 200)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_sanitize_filename_strips_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\secret.jpg") == "secret.jpg"
    assert sanitize_filename("flood survey #1!.png") == "flood_survey_1_.png"


def test_resolve_safe_path_blocks_traversal(tmp_path: Path):
    with pytest.raises(HTTPException) as exc:
        resolve_safe_path(tmp_path, "..")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_rejects_unsupported_extension(isolated_env):
    upload = UploadFile(
        file=io.BytesIO(b"hello"),
        filename="payload.exe",
        headers=Headers({"content-type": "application/octet-stream"}),
    )
    with pytest.raises(HTTPException) as exc:
        await validate_and_store_upload(upload, expected_kind="image")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_rejects_spoofed_png_magic_bytes(isolated_env):
    upload = UploadFile(
        file=io.BytesIO(b"NOT_A_REAL_PNG_FILE_CONTENT_123456"),
        filename="fake.png",
        headers=Headers({"content-type": "image/png"}),
    )
    with pytest.raises(HTTPException) as exc:
        await validate_and_store_upload(upload, expected_kind="image")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_accepts_valid_png_and_generates_uuid_filename(isolated_env):
    png_bytes = _make_png_bytes(160, 120)
    upload = UploadFile(
        file=io.BytesIO(png_bytes),
        filename="../evil_name.png",
        headers=Headers({"content-type": "image/png"}),
    )
    validated = await validate_and_store_upload(upload, expected_kind="image")
    assert validated.original_filename == "evil_name.png"
    assert validated.stored_filename.endswith(".png")
    assert validated.stored_filename != "evil_name.png"
    assert validated.stored_path.exists()
    assert validated.file_size_bytes == len(png_bytes)


@pytest.mark.asyncio
async def test_rejects_oversized_image(isolated_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("MAX_IMAGE_SIZE_MB", "1")
    from app.config import get_settings

    get_settings.cache_clear()
    huge_payload = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (1024 * 1024 + 512))
    upload = UploadFile(
        file=io.BytesIO(huge_payload),
        filename="huge.png",
        headers=Headers({"content-type": "image/png"}),
    )
    with pytest.raises(HTTPException) as exc:
        await validate_and_store_upload(upload, expected_kind="image")
    assert exc.value.status_code == 413


@pytest.mark.asyncio
async def test_rejects_corrupted_video(isolated_env):
    upload = UploadFile(
        file=io.BytesIO(b"\x00\x00\x00\x18ftypmp42CORRUPTED_DATA"),
        filename="broken.mp4",
        headers=Headers({"content-type": "video/mp4"}),
    )
    with pytest.raises(HTTPException) as exc:
        await validate_and_store_upload(upload, expected_kind="video")
    assert exc.value.status_code == 400
