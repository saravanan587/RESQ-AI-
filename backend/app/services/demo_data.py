"""Sample disaster asset fetcher/generator for self-contained demonstration & testing."""

import json
import urllib.request
from pathlib import Path
from typing import Dict, Tuple

import cv2
import numpy as np

from app.config import get_settings


def _draw_aerial_flood_scene(path: Path, is_after: bool = True) -> None:
    """
    Create a realistic synthetic UAV aerial flood scene (with rooftops, road corridor,
    muddy floodwater, and vehicle/person silhouettes) when external sample imagery is not cached.
    """
    w, h = 960, 540
    img = np.zeros((h, w, 3), dtype=np.uint8)

    # Background terrain: urban/suburban ground vs flood inundation
    if is_after:
        img[:, :] = (65, 88, 110)  # Muddy brown-grey floodwater in BGR
        # Higher-ground dry road/embankment on upper-right
        cv2.rectangle(img, (0, 0), (w, 130), (88, 102, 76), -1)
        cv2.rectangle(img, (540, 120), (960, 260), (92, 98, 92), -1)
        # Road strip
        cv2.rectangle(img, (0, 95), (960, 145), (70, 70, 75), -1)
        cv2.line(img, (0, 120), (960, 120), (190, 190, 170), 2)
    else:
        img[:, :] = (76, 112, 72)  # Pre-disaster dry green/earth terrain
        cv2.rectangle(img, (0, 95), (960, 145), (72, 72, 76), -1)
        cv2.rectangle(img, (0, 310), (960, 360), (72, 72, 76), -1)
        cv2.line(img, (0, 120), (960, 120), (200, 200, 180), 2)

    # Draw distinct rectilinear building rooftops
    rooftops = [
        (110, 210, 230, 310, (175, 165, 155)),
        (290, 240, 420, 350, (155, 175, 185)),
        (600, 170, 740, 255, (185, 180, 165)),
        (770, 320, 900, 430, (165, 150, 145)),
        (150, 380, 290, 480, (170, 170, 160)),
    ]
    for x1, y1, x2, y2, col in rooftops:
        cv2.rectangle(img, (x1, y1), (x2, y2), col, -1)
        cv2.rectangle(img, (x1, y1), (x2, y2), (35, 35, 40), 2)

    # Draw vehicles on road / submerged
    cv2.rectangle(img, (440, 102), (495, 134), (40, 60, 210), -1)
    cv2.rectangle(img, (630, 104), (695, 136), (220, 220, 225), -1)

    cv2.imwrite(str(path), img)


def ensure_sample_assets() -> Dict[str, Path]:
    """
    Ensure lightweight sample disaster images (including real public YOLO-detectable
    scene if reachable, plus clearly labeled before/after UAV flood demo assets) exist locally.
    """
    settings = get_settings()
    sample_dir = settings.sample_data_dir
    sample_dir.mkdir(parents=True, exist_ok=True)

    before_path = sample_dir / "demo_flood_before.jpg"
    after_path = sample_dir / "demo_flood_after.jpg"
    street_sample = sample_dir / "demo_rescue_street.jpg"
    meta_path = sample_dir / "demo_uav_metadata.json"

    if not before_path.exists():
        _draw_aerial_flood_scene(before_path, is_after=False)
    if not after_path.exists():
        _draw_aerial_flood_scene(after_path, is_after=True)

    # Try once to fetch Ultralytics' tiny public bus/person sample image for rich real YOLO detections
    if not street_sample.exists():
        try:
            url = "https://ultralytics.com/images/bus.jpg"
            req = urllib.request.Request(url, headers={"User-Agent": "RESQ-AI-Hackathon/1.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = resp.read()
            if len(data) > 5000:
                street_sample.write_bytes(data)
        except Exception:
            # Offline safe fallback: copy synthetic scene
            _draw_aerial_flood_scene(street_sample, is_after=True)

    if not meta_path.exists():
        demo_meta = {
            "latitude": 13.0785,
            "longitude": 80.2685,
            "altitude_m": 85.0,
            "gimbal_pitch_deg": -78.0,
            "yaw_deg": 18.0,
            "roll_deg": 0.0,
            "focal_length_mm": 24.0,
            "sensor_width_mm": 36.0,
            "is_simulated": True,
            "note": "Simulated UAV telemetry for hackathon demonstration around Chennai coastal corridor.",
        }
        meta_path.write_text(json.dumps(demo_meta, indent=2), encoding="utf-8")

    return {
        "before": before_path,
        "after": after_path,
        "street": street_sample,
        "metadata": meta_path,
    }


def create_demo_video(output_path: Path) -> Path:
    """Generate a compact synthetic UAV flyover video for demonstration/testing."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 640, 360
    fps = 12.0
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))
    try:
        for i in range(24):
            frame = np.zeros((h, w, 3), dtype=np.uint8)
            frame[:, :] = (65, 92, 112)
            # Moving rooftop & vehicle simulation
            offset = i * 6
            cv2.rectangle(frame, (80 + offset, 120), (190 + offset, 210), (175, 170, 160), -1)
            cv2.rectangle(frame, (80 + offset, 120), (190 + offset, 210), (30, 30, 35), 2)
            cv2.rectangle(frame, (320, 60 + i * 3), (380, 95 + i * 3), (40, 60, 210), -1)
            writer.write(frame)
    finally:
        writer.release()
    return output_path
