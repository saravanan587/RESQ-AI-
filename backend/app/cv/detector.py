"""Singleton YOLO object detector + transparent building footprint heuristic and OpenCV annotation."""

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.config import get_settings
from app.schemas.models import BoundingBox, DetectionRecord, GeoreferenceStatus

# Map COCO class names to disaster response object categories
COCO_CLASS_MAPPING: Dict[str, str] = {
    "person": "person",
    "car": "vehicle",
    "truck": "vehicle",
    "bus": "vehicle",
    "motorcycle": "vehicle",
    "bicycle": "vehicle",
    "boat": "vehicle",
    "train": "vehicle",
    "airplane": "vehicle",
}

CLASS_COLORS_BGR: Dict[str, Tuple[int, int, int]] = {
    "person": (68, 68, 239),     # Red-orange alert
    "vehicle": (11, 158, 245),   # Amber
    "building": (234, 179, 8),   # Cyan-blue / roof structure
}


class YOLODetector:
    """Thread-safe singleton wrapper around Ultralytics YOLO with graceful fallback."""

    _instance: Optional["YOLODetector"] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self.settings = get_settings()
        self._model = None
        self._model_loaded = False
        self._model_error: Optional[str] = None
        self._load_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "YOLODetector":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def ensure_loaded(self) -> bool:
        """Load the YOLO model once into memory."""
        if self._model_loaded:
            return self._model is not None
        with self._load_lock:
            if self._model_loaded:
                return self._model is not None
            try:
                from ultralytics import YOLO

                self._model = YOLO(self.settings.yolo_model_name)
                self._model_loaded = True
                self._model_error = None
                return True
            except Exception as exc:
                self._model = None
                self._model_loaded = True
                self._model_error = f"YOLO unavailable ({type(exc).__name__}); using OpenCV fallback"
                return False

    @property
    def status_info(self) -> Dict[str, object]:
        return {
            "model_name": self.settings.yolo_model_name,
            "loaded": self._model is not None,
            "initialized": self._model_loaded,
            "fallback_active": self._model_loaded and self._model is None,
            "note": self._model_error or "YOLO model loaded and cached in memory",
        }

    def _resize_for_inference(self, frame: np.ndarray) -> Tuple[np.ndarray, float]:
        """Resize image proportionally if larger than max_image_dimension for efficiency."""
        h, w = frame.shape[:2]
        max_dim = self.settings.max_image_dimension
        if max(h, w) <= max_dim:
            return frame, 1.0
        scale = max_dim / float(max(h, w))
        new_w = max(16, int(round(w * scale)))
        new_h = max(16, int(round(h * scale)))
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
        return resized, scale

    def _detect_building_footprints_heuristic(
        self,
        frame: np.ndarray,
        existing_boxes: List[Tuple[float, float, float, float]],
        session_id: str,
        file_id: str,
        source_file: str,
        timestamp: str,
        frame_index: Optional[int],
        video_timestamp_sec: Optional[float],
    ) -> List[DetectionRecord]:
        """
        Heuristic structural footprint detector for aerial/satellite rooftops when
        standard COCO YOLO weights lack a 'building' class.
        Clearly tagged with model_source='opencv_building_footprint_heuristic'.
        """
        h, w = frame.shape[:2]
        img_area = float(h * w)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 55, 160)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        buildings: List[DetectionRecord] = []
        min_area = img_area * 0.004
        max_area = img_area * 0.22

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area or area > max_area:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            rect_area = float(bw * bh)
            if rect_area <= 0:
                continue
            rectangularity = area / rect_area
            aspect = max(bw / max(bh, 1), bh / max(bw, 1))
            if rectangularity < 0.58 or aspect > 4.0:
                continue

            # Skip if heavily overlapping an already detected person/vehicle
            x1, y1, x2, y2 = float(x), float(y), float(x + bw), float(y + bh)
            overlaps = False
            for ex1, ey1, ex2, ey2 in existing_boxes:
                ix1, iy1 = max(x1, ex1), max(y1, ey1)
                ix2, iy2 = min(x2, ex2), min(y2, ey2)
                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    if inter / min(rect_area, max(1.0, (ex2 - ex1) * (ey2 - ey1))) > 0.45:
                        overlaps = True
                        break
            if overlaps:
                continue

            conf = round(min(0.82, 0.48 + (rectangularity - 0.58) * 0.75), 3)
            buildings.append(
                DetectionRecord(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    file_id=file_id,
                    object_class="building",
                    raw_label="building_footprint",
                    confidence=conf,
                    bbox=BoundingBox(
                        x1=round(x1, 1),
                        y1=round(y1, 1),
                        x2=round(x2, 1),
                        y2=round(y2, 1),
                    ),
                    frame_index=frame_index,
                    video_timestamp_sec=video_timestamp_sec,
                    georef_status=GeoreferenceStatus.UNAVAILABLE,
                    georef_note="Pending geospatial projection",
                    timestamp=timestamp,
                    source_file=source_file,
                    model_source="opencv_building_footprint_heuristic",
                )
            )
            if len(buildings) >= 18:
                break
        return buildings

    def detect_frame(
        self,
        frame: np.ndarray,
        session_id: str,
        file_id: str,
        source_file: str,
        frame_index: Optional[int] = None,
        video_timestamp_sec: Optional[float] = None,
        include_building_heuristic: bool = True,
    ) -> List[DetectionRecord]:
        """Run YOLO detection on a BGR numpy frame and return typed DetectionRecord list."""
        has_yolo = self.ensure_loaded()
        resized, scale = self._resize_for_inference(frame)
        inv_scale = 1.0 / scale
        now = datetime.now(timezone.utc).isoformat()

        records: List[DetectionRecord] = []
        raw_boxes: List[Tuple[float, float, float, float]] = []

        if has_yolo and self._model is not None:
            results = self._model.predict(
                source=resized,
                conf=self.settings.yolo_confidence_threshold,
                verbose=False,
            )
            for res in results:
                names = res.names or {}
                if res.boxes is None:
                    continue
                for box in res.boxes:
                    cls_idx = int(box.cls[0].item())
                    raw_label = str(names.get(cls_idx, cls_idx)).lower()
                    mapped_class = COCO_CLASS_MAPPING.get(raw_label)
                    if not mapped_class:
                        continue
                    conf = float(box.conf[0].item())
                    bx1, by1, bx2, by2 = [float(v) * inv_scale for v in box.xyxy[0].tolist()]
                    raw_boxes.append((bx1, by1, bx2, by2))
                    records.append(
                        DetectionRecord(
                            id=str(uuid.uuid4()),
                            session_id=session_id,
                            file_id=file_id,
                            object_class=mapped_class,
                            raw_label=raw_label,
                            confidence=round(conf, 4),
                            bbox=BoundingBox(
                                x1=round(bx1, 1),
                                y1=round(by1, 1),
                                x2=round(bx2, 1),
                                y2=round(by2, 1),
                            ),
                            frame_index=frame_index,
                            video_timestamp_sec=video_timestamp_sec,
                            georef_status=GeoreferenceStatus.UNAVAILABLE,
                            georef_note="Pending geospatial projection",
                            timestamp=now,
                            source_file=source_file,
                            model_source=self.settings.yolo_model_name,
                        )
                    )
        else:
            # OpenCV HOG pedestrian fallback when YOLO weights are unavailable offline
            hog = cv2.HOGDescriptor()
            hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            rects, weights = hog.detectMultiScale(
                resized, winStride=(8, 8), padding=(8, 8), scale=1.05
            )
            for (x, y, rw, rh), weight in zip(rects, weights):
                bx1 = float(x) * inv_scale
                by1 = float(y) * inv_scale
                bx2 = float(x + rw) * inv_scale
                by2 = float(y + rh) * inv_scale
                raw_boxes.append((bx1, by1, bx2, by2))
                records.append(
                    DetectionRecord(
                        id=str(uuid.uuid4()),
                        session_id=session_id,
                        file_id=file_id,
                        object_class="person",
                        raw_label="person_hog",
                        confidence=round(min(0.95, float(weight)), 4),
                        bbox=BoundingBox(
                            x1=round(bx1, 1),
                            y1=round(by1, 1),
                            x2=round(bx2, 1),
                            y2=round(by2, 1),
                        ),
                        frame_index=frame_index,
                        video_timestamp_sec=video_timestamp_sec,
                        georef_status=GeoreferenceStatus.UNAVAILABLE,
                        georef_note="Pending geospatial projection",
                        timestamp=now,
                        source_file=source_file,
                        model_source="opencv_hog_fallback",
                    )
                )

        if include_building_heuristic:
            records.extend(
                self._detect_building_footprints_heuristic(
                    frame=frame,
                    existing_boxes=raw_boxes,
                    session_id=session_id,
                    file_id=file_id,
                    source_file=source_file,
                    timestamp=now,
                    frame_index=frame_index,
                    video_timestamp_sec=video_timestamp_sec,
                )
            )
        return records

    @staticmethod
    def draw_annotations(frame: np.ndarray, detections: List[DetectionRecord]) -> np.ndarray:
        """Render clean bounding boxes and class/confidence labels onto a frame copy."""
        annotated = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = (
                int(det.bbox.x1),
                int(det.bbox.y1),
                int(det.bbox.x2),
                int(det.bbox.y2),
            )
            color = CLASS_COLORS_BGR.get(det.object_class, (200, 200, 200))
            thickness = 2 if det.object_class != "building" else 1
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)
            label = f"{det.object_class} ({det.raw_label}) {int(det.confidence * 100)}%"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
            text_y = max(y1, th + 8)
            cv2.rectangle(
                annotated,
                (x1, text_y - th - 6),
                (x1 + tw + 8, text_y),
                color,
                -1,
            )
            cv2.putText(
                annotated,
                label,
                (x1 + 4, text_y - 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (15, 23, 42),
                1,
                cv2.LINE_AA,
            )
        return annotated

    def detect_image_file(
        self,
        image_path: Path,
        output_path: Path,
        session_id: str,
        file_id: str,
        source_file: str,
    ) -> Tuple[List[DetectionRecord], np.ndarray]:
        """Load image, run detection, save annotated output, and return records + frame."""
        frame = cv2.imread(str(image_path))
        if frame is None:
            raise ValueError(f"Could not decode image at {image_path}")
        detections = self.detect_frame(
            frame=frame,
            session_id=session_id,
            file_id=file_id,
            source_file=source_file,
        )
        annotated = self.draw_annotations(frame, detections)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(output_path), annotated)
        return detections, frame
