"""Camera-geometry and UTM projection utilities for converting image detections to WGS84 coordinates."""

import math
from functools import lru_cache
from typing import Optional, Tuple

import numpy as np
from pyproj import Transformer

from app.schemas.models import BoundingBox, CameraMetadata, GeoreferenceStatus


def get_utm_epsg(latitude: float, longitude: float) -> str:
    """Determine the appropriate WGS84 UTM EPSG code for any lat/lon."""
    zone = int((longitude + 180.0) / 6.0) + 1
    zone = max(1, min(60, zone))
    base = 32600 if latitude >= 0 else 32700
    return f"EPSG:{base + zone}"


@lru_cache(maxsize=32)
def _get_utm_transformers(utm_epsg: str) -> Tuple[Transformer, Transformer]:
    to_utm = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)
    to_wgs = Transformer.from_crs(utm_epsg, "EPSG:4326", always_xy=True)
    return to_utm, to_wgs


def _resolve_focal_length_px(metadata: CameraMetadata) -> Tuple[Optional[float], bool]:
    """
    Compute focal length in pixels from intrinsic camera parameters.
    Returns (f_px, has_precise_intrinsics).
    """
    w = metadata.image_width_px or 1280
    if metadata.focal_length_mm and metadata.sensor_width_mm:
        return (metadata.focal_length_mm / metadata.sensor_width_mm) * float(w), True
    if metadata.hfov_deg:
        half_rad = math.radians(metadata.hfov_deg / 2.0)
        return (float(w) / 2.0) / math.tan(half_rad), True
    if metadata.focal_length_mm and metadata.gsd_m_per_px is None:
        # Typical 1/2.3-inch UAV sensor width (~6.17 mm) when focal length is in EXIF but sensor width is omitted
        return (metadata.focal_length_mm / 6.17) * float(w), False
    if metadata.gsd_m_per_px and metadata.altitude_m:
        return metadata.altitude_m / metadata.gsd_m_per_px, True
    # Fallback typical wide-angle UAV HFOV (~78 deg)
    return (float(w) / 2.0) / math.tan(math.radians(39.0)), False


def project_pixel_to_wgs84(
    u_px: float,
    v_px: float,
    metadata: CameraMetadata,
) -> Tuple[Optional[float], Optional[float], GeoreferenceStatus, str]:
    """
    Project an image pixel (u_px, v_px) onto the local ground plane and transform to WGS84 (lat, lon).

    Strictly refuses to invent coordinates if GPS or altitude metadata is missing.
    """
    if metadata.latitude is None or metadata.longitude is None:
        return (
            None,
            None,
            GeoreferenceStatus.UNAVAILABLE,
            "Missing UAV GPS coordinates; precise georeferencing unavailable.",
        )

    if metadata.altitude_m is None or metadata.altitude_m <= 0:
        return (
            None,
            None,
            GeoreferenceStatus.UNAVAILABLE,
            "Missing UAV altitude AGL; ground projection unavailable without scale.",
        )

    w = float(metadata.image_width_px or 1280)
    h = float(metadata.image_height_px or 720)
    cx = w / 2.0
    cy = h / 2.0

    f_px, has_precise_intrinsics = _resolve_focal_length_px(metadata)
    if f_px is None or f_px <= 0:
        return (
            None,
            None,
            GeoreferenceStatus.UNAVAILABLE,
            "Invalid camera focal parameters.",
        )

    # Camera coordinates: +x right, +y down in image, +z forward along optical axis
    ray_cam = np.array([(u_px - cx) / f_px, (v_px - cy) / f_px, 1.0], dtype=float)

    # Gimbal pitch: -90 deg means straight down (nadir). 0 deg means horizontal forward.
    pitch_deg = metadata.gimbal_pitch_deg if metadata.gimbal_pitch_deg is not None else -90.0
    tilt_from_nadir = math.radians(90.0 + pitch_deg)
    yaw_rad = math.radians(metadata.yaw_deg or 0.0)
    roll_rad = math.radians(metadata.roll_deg or 0.0)

    # First map camera frame (z=optical axis, x=right, y=down) at nadir to local ENU (East, North, Up):
    # At nadir (pitch=-90, yaw=0): camera +x -> East (+x), camera -y -> North (+y), camera +z -> Down (-z)
    # Apply roll around camera z, then pitch tilt toward +North, then yaw clockwise from North.
    cos_r, sin_r = math.cos(roll_rad), math.sin(roll_rad)
    rx = ray_cam[0] * cos_r - ray_cam[1] * sin_r
    ry = ray_cam[0] * sin_r + ray_cam[1] * cos_r
    rz = ray_cam[2]

    # At nadir: east_0 = rx, north_0 = -ry, down_0 = rz
    # Tilt toward North by tilt_from_nadir around East axis:
    cos_t, sin_t = math.cos(tilt_from_nadir), math.sin(tilt_from_nadir)
    east_1 = rx
    north_1 = (-ry) * cos_t + rz * sin_t
    down_1 = (-ry) * (-sin_t) + rz * cos_t

    if down_1 <= 0.05:
        return (
            None,
            None,
            GeoreferenceStatus.UNAVAILABLE,
            "Camera ray points at or above horizon; cannot intersect ground plane.",
        )

    # Rotate in horizontal plane by yaw (clockwise from North)
    cos_y, sin_y = math.cos(yaw_rad), math.sin(yaw_rad)
    east_enu = east_1 * cos_y + north_1 * sin_y
    north_enu = -east_1 * sin_y + north_1 * cos_y

    # Scale ray to intersect ground at distance altitude_m downward
    scale = float(metadata.altitude_m) / float(down_1)
    dx_east_m = float(east_enu * scale)
    dy_north_m = float(north_enu * scale)

    # Guard unreasonable horizon projections (> 5 km from UAV)
    if math.hypot(dx_east_m, dy_north_m) > 5000.0:
        return (
            None,
            None,
            GeoreferenceStatus.UNAVAILABLE,
            "Projected ground offset exceeds 5 km validity limit.",
        )

    utm_epsg = get_utm_epsg(metadata.latitude, metadata.longitude)
    to_utm, to_wgs = _get_utm_transformers(utm_epsg)
    e0, n0 = to_utm.transform(metadata.longitude, metadata.latitude)
    lon, lat = to_wgs.transform(e0 + dx_east_m, n0 + dy_north_m)

    status = (
        GeoreferenceStatus.PRECISE_METADATA
        if has_precise_intrinsics and not metadata.is_simulated
        else GeoreferenceStatus.ESTIMATED_SENSOR
    )
    note = (
        f"Projected via {utm_epsg} at {metadata.altitude_m:.1f}m AGL "
        f"(pitch {pitch_deg:.1f}°, yaw {metadata.yaw_deg or 0.0:.1f}°)"
    )
    if metadata.is_simulated:
        note += " [simulated demonstration metadata]"
    elif not has_precise_intrinsics:
        note += " [estimated default camera FOV]"

    return round(float(lat), 7), round(float(lon), 7), status, note


def project_bbox_to_wgs84(
    bbox: BoundingBox,
    metadata: CameraMetadata,
) -> Tuple[Optional[float], Optional[float], GeoreferenceStatus, str]:
    """Project the ground-contact bottom-center of a bounding box to WGS84 coordinates."""
    u_px = (bbox.x1 + bbox.x2) / 2.0
    v_px = bbox.y2
    return project_pixel_to_wgs84(u_px, v_px, metadata)
