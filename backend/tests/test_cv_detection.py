"""Computer vision detection, annotation, and video sampling tests."""

from pathlib import Path

import cv2
import numpy as np

from app.cv.detector import YOLODetector
from app.cv.video_processor import process_video_file
from app.services.demo_data import create_demo_video, ensure_sample_assets


def test_detector_singleton_instance():
    d1 = YOLODetector.get_instance()
    d2 = YOLODetector.get_instance()
    assert d1 is d2


def test_image_detection_creates_annotated_output(isolated_env, tmp_path: Path):
    assets = ensure_sample_assets()
    detector = YOLODetector.get_instance()
    out_img = tmp_path / "annotated.jpg"
    detections, frame = detector.detect_image_file(
        image_path=assets["after"],
        output_path=out_img,
        session_id="sess-cv-1",
        file_id="file-cv-1",
        source_file="demo_flood_after.jpg",
    )
    assert frame is not None
    assert out_img.exists()
    assert out_img.stat().st_size > 1000
    # Synthetic scene contains rectangular rooftops so building heuristic finds structures
    assert isinstance(detections, list)
    for det in detections:
        assert 0.0 <= det.confidence <= 1.0
        assert det.bbox.x2 >= det.bbox.x1
        assert det.bbox.y2 >= det.bbox.y1


def test_video_processor_generates_annotated_video_and_samples_frames(isolated_env, tmp_path: Path):
    raw_video = tmp_path / "sample.mp4"
    create_demo_video(raw_video)
    out_base = tmp_path / "annotated_video"

    detections, frame_summaries, final_path, rep_frame = process_video_file(
        video_path=raw_video,
        output_base_path=out_base,
        session_id="sess-vid-1",
        file_id="file-vid-1",
        source_file="sample.mp4",
    )
    assert final_path.exists()
    assert final_path.stat().st_size > 500
    assert len(frame_summaries) >= 2
    assert rep_frame is not None
    assert isinstance(detections, list)
