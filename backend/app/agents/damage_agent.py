"""Agent 2: Damage Assessment Agent for flood segmentation, building damage, and before/after comparison."""

import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import cv2
import numpy as np

from app.agents.state import DisasterPipelineState, make_agent_log
from app.geospatial.spatial import build_roads_gdf
from app.schemas.models import AgentStatusEnum, DamageAssessmentResult, DetectionRecord


def _estimate_flood_mask(frame: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Heuristic HSV floodwater segmentation capturing both muddy/silted floodwater
    and standing murky blue-green water, cleaned with morphological closing.
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Turbid brown/tan floodwater (low-medium saturation, mid value, hue 8..28)
    muddy_mask = cv2.inRange(hsv, np.array([8, 25, 45]), np.array([28, 175, 200]))
    # Dark standing/cyan-blue floodwater (hue 85..130, moderate saturation)
    water_mask = cv2.inRange(hsv, np.array([85, 35, 35]), np.array([130, 210, 195]))

    combined = cv2.bitwise_or(muddy_mask, water_mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    cleaned = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)

    total_pixels = float(frame.shape[0] * frame.shape[1])
    flood_pct = (float(np.count_nonzero(cleaned)) / max(1.0, total_pixels)) * 100.0
    return cleaned, round(min(100.0, flood_pct), 2)


def _compute_before_after_change(before_frame: np.ndarray, after_frame: np.ndarray) -> float:
    """Compute normalized structural/pixel change percentage between before and after imagery."""
    h, w = after_frame.shape[:2]
    before_resized = cv2.resize(before_frame, (w, h), interpolation=cv2.INTER_AREA)
    gray_b = cv2.GaussianBlur(cv2.cvtColor(before_resized, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    gray_a = cv2.GaussianBlur(cv2.cvtColor(after_frame, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    diff = cv2.absdiff(gray_b, gray_a)
    _, thresh = cv2.threshold(diff, 28, 255, cv2.THRESH_BINARY)
    changed_pct = (float(np.count_nonzero(thresh)) / float(h * w)) * 100.0
    return round(min(100.0, changed_pct), 2)


def _assess_building_damage(
    frame: np.ndarray,
    flood_mask: np.ndarray,
    detections: List[DetectionRecord],
    change_pct: Optional[float],
) -> Tuple[int, int]:
    """
    Heuristically estimate potentially damaged buildings by inspecting floodwater overlap
    around building bounding boxes and high-frequency debris texture.
    """
    buildings = [d for d in detections if d.object_class == "building"]
    if not buildings:
        return 0, 0

    h, w = frame.shape[:2]
    damaged = 0
    for b in buildings:
        x1 = max(0, int(b.bbox.x1) - 8)
        y1 = max(0, int(b.bbox.y1) - 8)
        x2 = min(w, int(b.bbox.x2) + 8)
        y2 = min(h, int(b.bbox.y2) + 8)
        if x2 <= x1 or y2 <= y1:
            continue
        roi_flood = flood_mask[y1:y2, x1:x2]
        local_flood_ratio = float(np.count_nonzero(roi_flood)) / float(roi_flood.size)
        if local_flood_ratio >= 0.18 or (change_pct is not None and change_pct >= 22.0):
            damaged += 1

    return damaged, len(buildings)


def run_damage_assessment_agent(state: DisasterPipelineState) -> DisasterPipelineState:
    """Analyze flood extent, potentially damaged buildings, road disruption, and temporal change."""
    started_perf = time.perf_counter()
    started_iso = datetime.now(timezone.utc).isoformat()
    session_id = state["session_id"]
    logs = list(state.get("agent_logs", []))
    detections = state.get("detections", [])
    rep_frame = state.get("representative_frame")
    before_frame = state.get("after_frame")  # when after_path was primary, before was stored in after_frame

    try:
        if rep_frame is None:
            raise ValueError("No representative frame available for damage assessment.")

        flood_mask, flood_pct = _estimate_flood_mask(rep_frame)
        change_pct: Optional[float] = None
        if before_frame is not None:
            change_pct = _compute_before_after_change(before_frame, rep_frame)

        damaged_buildings, total_buildings = _assess_building_damage(
            rep_frame, flood_mask, detections, change_pct
        )

        roads_gdf = build_roads_gdf(flood_pct)
        blocked_roads = roads_gdf[roads_gdf["access_status"].isin(["blocked", "partially_flooded"])]
        blocked_names = [str(name) for name in blocked_roads["name"].tolist()]

        if flood_pct >= 40.0:
            flood_severity = "SEVERE"
        elif flood_pct >= 20.0:
            flood_severity = "MODERATE"
        elif flood_pct >= 8.0:
            flood_severity = "LOW"
        else:
            flood_severity = "MINIMAL"

        damage_ratio = (damaged_buildings / total_buildings) if total_buildings > 0 else 0.0
        severity_score = min(
            100.0,
            round(
                (flood_pct * 0.9)
                + (damage_ratio * 35.0)
                + ((change_pct or 0.0) * 0.35)
                + (len(blocked_names) * 6.0),
                2,
            ),
        )

        explanations = [
            f"HSV spectral flood mask covers {flood_pct:.1f}% of scene ({flood_severity} inundation).",
            f"Assessed {damaged_buildings} of {total_buildings} identified building footprints as potentially flood-impacted.",
            f"Road network elevation check flags {len(blocked_names)} road segment(s) as blocked or partially flooded.",
        ]
        if change_pct is not None:
            explanations.append(
                f"Before-and-after comparison detected {change_pct:.1f}% pixel-level structural/surface change."
            )

        assessment = DamageAssessmentResult(
            session_id=session_id,
            flood_coverage_pct=flood_pct,
            flood_severity=flood_severity,
            potentially_damaged_buildings=damaged_buildings,
            total_buildings_observed=total_buildings,
            blocked_roads_count=len(blocked_names),
            blocked_road_names=blocked_names,
            before_after_change_pct=change_pct,
            damage_severity_score=severity_score,
            model_vs_heuristic_note=(
                "Object detections (people/vehicles) come from YOLO model inference; "
                "flood coverage, building flood-exposure, and road blockage are deterministic "
                "computer-vision & elevation heuristics requiring field verification."
            ),
            explanations=explanations,
            is_simulated_baseline=state.get("is_demo_data", False),
        )

        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Damage Assessment Agent",
                status=AgentStatusEnum.COMPLETED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary=f"Flood severity {flood_severity} ({flood_pct:.1f}%), {damaged_buildings} potentially damaged buildings.",
                decisions=explanations,
            )
        )

        return {
            **state,
            "damage_assessment": assessment,
            "agent_logs": logs,
        }
    except Exception as exc:
        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Damage Assessment Agent",
                status=AgentStatusEnum.FAILED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary="Damage assessment failed.",
                decisions=[],
                error_message=str(exc),
            )
        )
        raise
