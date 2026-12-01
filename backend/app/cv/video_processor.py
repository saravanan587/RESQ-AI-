"""Memory-conscious drone video frame sampler and annotated video generator."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.config import get_settings
from app.cv.detector import YOLODetector
from app.schemas.models import DetectionRecord


def _create_video_writer(
    base_output_path: Path, fps: float, width: int, height: int
) -> Tuple[cv2.VideoWriter, Path]:
    """
    Create a browser-compatible VideoWriter (prefer WebM VP8/mp4v fallback)
    without requiring extra proprietary binaries.
    """
    candidates = [
        (".webm", "VP80"),
        (".mp4", "avc1"),
        (".mp4", "mp4v"),
    ]
    for ext, fourcc_str in candidates:
        candidate_path = base_output_path.with_suffix(ext)
        fourcc = cv2.VideoWriter_fourcc(*fourcc_str)
        writer = cv2.VideoWriter(str(candidate_path), fourcc, fps, (width, height))
        if writer.isOpened():
            return writer, candidate_path
        writer.release()
    raise RuntimeError("No compatible OpenCV VideoWriter codec available.")


def process_video_file(
    video_path: Path,
    output_base_path: Path,
    session_id: str,
    file_id: str,
    source_file: str,
) -> Tuple[List[DetectionRecord], List[Dict[str, Any]], Path, Optional[np.ndarray]]:
    """
    Stream video frames, run sampled YOLO inference, write annotated video,
    and return detections, per-frame telemetry, final output path, and representative frame.
    """
    settings = get_settings()
    detector = YOLODetector.get_instance()

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Unable to open video file: {video_path}")

    try:
        native_fps = cap.get(cv2.CAP_PROP_FPS)
        if not native_fps or native_fps <= 0 or native_fps > 120:
            native_fps = 24.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if width <= 0 or height <= 0:
            raise ValueError("Invalid video frame dimensions.")

        sample_interval = max(1, int(round(native_fps / settings.video_frame_sample_fps)))
        output_base_path.parent.mkdir(parents=True, exist_ok=True)
        writer, final_output_path = _create_video_writer(
            output_base_path, native_fps, width, height
        )

        all_detections: List[DetectionRecord] = []
        frame_summaries: List[Dict[str, Any]] = []
        last_detections: List[DetectionRecord] = []
        representative_frame: Optional[np.ndarray] = None

        frame_idx = 0
        processed_samples = 0
        max_total_frames = int(settings.video_max_frames * sample_interval)

        try:
            while frame_idx < max_total_frames:
                ret, frame = cap.read()
                if not ret or frame is None:
                    break

                if representative_frame is None:
                    representative_frame = frame.copy()

                if frame_idx % sample_interval == 0 and processed_samples < settings.video_max_frames:
                    ts_sec = round(frame_idx / native_fps, 2)
                    frame_dets = detector.detect_frame(
                        frame=frame,
                        session_id=session_id,
                        file_id=file_id,
                        source_file=source_file,
                        frame_index=frame_idx,
                        video_timestamp_sec=ts_sec,
                        include_building_heuristic=False,
                    )
                    last_detections = frame_dets
                    all_detections.extend(frame_dets)
                    processed_samples += 1

                    counts = {"person": 0, "vehicle": 0, "building": 0}
                    for d in frame_dets:
                        counts[d.object_class] = counts.get(d.object_class, 0) + 1
                    frame_summaries.append(
                        {
                            "frame_index": frame_idx,
                            "timestamp_sec": ts_sec,
                            "total_detections": len(frame_dets),
                            "counts": counts,
                        }
                    )
                    # Pick frame with highest person+vehicle count as representative for damage analysis
                    if frame_dets and (
                        representative_frame is None or len(frame_dets) > 0
                    ):
                        representative_frame = frame.copy()

                annotated = detector.draw_annotations(frame, last_detections)
                writer.write(annotated)
                frame_idx += 1
        finally:
            writer.release()
    finally:
        cap.release()

    return all_detections, frame_summaries, final_output_path, representative_frame
