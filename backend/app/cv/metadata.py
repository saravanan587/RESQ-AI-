"""EXIF GPS and camera metadata extraction utilities."""

import json
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import ExifTags, Image

from app.schemas.models import CameraMetadata


def _rational_to_float(val: Any) -> float:
    """Convert PIL EXIF IFDRational or (num, den) tuple to float safely."""
    if isinstance(val, tuple) and len(val) == 2 and val[1] != 0:
        return float(val[0]) / float(val[1])
    return float(val)


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    """Convert EXIF degrees/minutes/seconds tuple + hemisphere ref to decimal degrees."""
    try:
        deg = _rational_to_float(dms[0])
        minutes = _rational_to_float(dms[1])
        seconds = _rational_to_float(dms[2])
        decimal = deg + (minutes / 60.0) + (seconds / 3600.0)
        if ref in ("S", "W"):
            decimal = -decimal
        return round(decimal, 7)
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def extract_camera_metadata(
    image_path: Path,
    override_json: Optional[str] = None,
) -> CameraMetadata:
    """
    Extract GPS and camera parameters from image EXIF tags and/or explicit JSON metadata.

    Never fabricates coordinates: returns source='none' with null lat/lon when absent.
    """
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    exif_lat: Optional[float] = None
    exif_lon: Optional[float] = None
    exif_alt: Optional[float] = None
    exif_focal: Optional[float] = None

    try:
        with Image.open(image_path) as img:
            width_px, height_px = img.size
            raw_exif = img.getexif()
            if raw_exif:
                tag_map = {ExifTags.TAGS.get(k, k): v for k, v in raw_exif.items()}
                if "FocalLength" in tag_map:
                    try:
                        exif_focal = round(_rational_to_float(tag_map["FocalLength"]), 3)
                    except (TypeError, ValueError, ZeroDivisionError):
                        exif_focal = None

                gps_ifd = raw_exif.get_ifd(ExifTags.IFD.GPSInfo)
                if gps_ifd:
                    gps_tags = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                    if "GPSLatitude" in gps_tags and "GPSLatitudeRef" in gps_tags:
                        exif_lat = _dms_to_decimal(
                            gps_tags["GPSLatitude"], str(gps_tags["GPSLatitudeRef"])
                        )
                    if "GPSLongitude" in gps_tags and "GPSLongitudeRef" in gps_tags:
                        exif_lon = _dms_to_decimal(
                            gps_tags["GPSLongitude"], str(gps_tags["GPSLongitudeRef"])
                        )
                    if "GPSAltitude" in gps_tags:
                        try:
                            alt_val = _rational_to_float(gps_tags["GPSAltitude"])
                            alt_ref = gps_tags.get("GPSAltitudeRef", 0)
                            if alt_ref == 1 or alt_ref == b"\x01":
                                alt_val = -alt_val
                            exif_alt = round(abs(alt_val), 2)
                        except (TypeError, ValueError, ZeroDivisionError):
                            exif_alt = None
    except Exception:
        pass

    merged: Dict[str, Any] = {
        "latitude": exif_lat,
        "longitude": exif_lon,
        "altitude_m": exif_alt,
        "focal_length_mm": exif_focal,
        "image_width_px": width_px,
        "image_height_px": height_px,
        "source": "exif" if (exif_lat is not None and exif_lon is not None) else "none",
        "is_simulated": False,
    }

    if override_json:
        try:
            parsed = json.loads(override_json)
            if isinstance(parsed, dict):
                for key in (
                    "latitude",
                    "longitude",
                    "altitude_m",
                    "gimbal_pitch_deg",
                    "yaw_deg",
                    "roll_deg",
                    "focal_length_mm",
                    "sensor_width_mm",
                    "sensor_height_mm",
                    "hfov_deg",
                    "gsd_m_per_px",
                    "is_simulated",
                ):
                    if parsed.get(key) is not None:
                        merged[key] = parsed[key]
                if merged.get("latitude") is not None and merged.get("longitude") is not None:
                    merged["source"] = (
                        "demo_simulated" if merged.get("is_simulated") else "user_metadata"
                    )
        except json.JSONDecodeError:
            pass

    return CameraMetadata(**merged)
