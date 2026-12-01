"""Agent 4: Risk Prioritisation Agent with transparent configurable scoring."""

import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.agents.state import DisasterPipelineState, make_agent_log
from app.schemas.models import (
    AgentStatusEnum,
    DamageAssessmentResult,
    DetectionRecord,
    GeospatialSummary,
    RiskAssessmentRecord,
    RiskCategory,
    RiskWeights,
)


def categorize_risk_score(score: float) -> RiskCategory:
    """Map normalized 0-100 risk score to categorical emergency priority."""
    if score >= 75.0:
        return RiskCategory.CRITICAL
    if score >= 55.0:
        return RiskCategory.HIGH
    if score >= 30.0:
        return RiskCategory.MEDIUM
    return RiskCategory.LOW


def compute_zone_risk_score(
    people_count: int,
    damaged_buildings: int,
    flood_coverage_pct: float,
    blocked_roads_count: int,
    nearest_facility_km: Optional[float],
    weights: RiskWeights,
) -> Tuple[float, RiskCategory, List[str]]:
    """
    Compute explainable 0-100 risk score from normalized disaster factors and configurable weights.
    """
    total_w = (
        weights.people
        + weights.damage
        + weights.flood
        + weights.road_access
        + weights.facility_proximity
    )
    nw = {
        "people": weights.people / total_w,
        "damage": weights.damage / total_w,
        "flood": weights.flood / total_w,
        "road": weights.road_access / total_w,
        "facility": weights.facility_proximity / total_w,
    }

    # Normalize each component onto 0..100
    people_sub = min(100.0, people_count * 14.0)
    damage_sub = min(100.0, damaged_buildings * 22.0)
    flood_sub = min(100.0, flood_coverage_pct * 1.8)
    road_sub = min(100.0, blocked_roads_count * 35.0)
    if nearest_facility_km is None:
        facility_sub = 45.0  # Unknown distance moderate penalty
    else:
        facility_sub = min(100.0, nearest_facility_km * 12.0)

    score = round(
        people_sub * nw["people"]
        + damage_sub * nw["damage"]
        + flood_sub * nw["flood"]
        + road_sub * nw["road"]
        + facility_sub * nw["facility"],
        2,
    )
    category = categorize_risk_score(score)

    reasons: List[str] = []
    if people_count > 0:
        reasons.append(f"{people_count} exposed person(s) detected (sub-score {people_sub:.0f}/100, weight {nw['people']:.0%}).")
    else:
        reasons.append("No exposed persons detected in this sector.")
    if damaged_buildings > 0:
        reasons.append(f"{damaged_buildings} potentially damaged/flooded building(s) (sub-score {damage_sub:.0f}/100).")
    reasons.append(f"Flood inundation estimated at {flood_coverage_pct:.1f}% (sub-score {flood_sub:.0f}/100).")
    if blocked_roads_count > 0:
        reasons.append(f"{blocked_roads_count} road segment(s) obstructed/flooded (access penalty {road_sub:.0f}/100).")
    if nearest_facility_km is not None:
        reasons.append(f"Nearest emergency facility is {nearest_facility_km:.2f} km away.")
    else:
        reasons.append("Facility proximity unverified due to missing georeferencing metadata.")

    return score, category, reasons


def compute_risk_assessments(
    session_id: str,
    detections: List[DetectionRecord],
    damage: DamageAssessmentResult,
    geo: GeospatialSummary,
    weights: RiskWeights,
) -> List[RiskAssessmentRecord]:
    """Partition detections into spatial or image-quadrant sectors and rank them by risk."""
    img_w = (geo.metadata_used.image_width_px if geo.metadata_used else None) or 1280
    img_h = (geo.metadata_used.image_height_px if geo.metadata_used else None) or 720

    # Group detections into up to 4 spatial quadrants so operators get granular sector prioritization
    buckets: Dict[str, List[DetectionRecord]] = {
        "North-West Sector": [],
        "North-East Sector": [],
        "South-West Sector": [],
        "South-East Sector": [],
    }
    for det in detections:
        cx = (det.bbox.x1 + det.bbox.x2) / 2.0
        cy = (det.bbox.y1 + det.bbox.y2) / 2.0
        ns = "North" if cy < (img_h / 2.0) else "South"
        ew = "West" if cx < (img_w / 2.0) else "East"
        buckets[f"{ns}-{ew} Sector"].append(det)

    nearest_fac_km = geo.nearby_facilities[0].distance_km if geo.nearby_facilities else None
    records: List[RiskAssessmentRecord] = []

    for zone_name, items in buckets.items():
        if not items and any(len(v) > 0 for v in buckets.values()):
            continue

        people_cnt = sum(1 for d in items if d.object_class == "person")
        buildings_in_zone = sum(1 for d in items if d.object_class == "building")
        # Proportionally distribute damaged buildings across sectors with buildings
        if damage.total_buildings_observed > 0 and buildings_in_zone > 0:
            est_damaged = max(
                1 if damage.potentially_damaged_buildings > 0 else 0,
                round(damage.potentially_damaged_buildings * (buildings_in_zone / damage.total_buildings_observed)),
            )
        else:
            est_damaged = damage.potentially_damaged_buildings if not detections else 0

        score, category, reasons = compute_zone_risk_score(
            people_count=people_cnt,
            damaged_buildings=est_damaged,
            flood_coverage_pct=damage.flood_coverage_pct,
            blocked_roads_count=damage.blocked_roads_count,
            nearest_facility_km=nearest_fac_km,
            weights=weights,
        )

        lats = [d.latitude for d in items if d.latitude is not None]
        lons = [d.longitude for d in items if d.longitude is not None]
        zone_lat = round(sum(lats) / len(lats), 7) if lats else geo.center_lat
        zone_lon = round(sum(lons) / len(lons), 7) if lons else geo.center_lon

        if category == RiskCategory.CRITICAL:
            action = "Immediate search-and-rescue staging & boat/medical dispatch recommended."
        elif category == RiskCategory.HIGH:
            action = "Priority reconnaissance, evacuation support, and medical standby recommended."
        elif category == RiskCategory.MEDIUM:
            action = "Monitor flood progression and keep road access advisories active."
        else:
            action = "Routine monitoring; maintain situational awareness."

        records.append(
            RiskAssessmentRecord(
                id=str(uuid.uuid4()),
                session_id=session_id,
                zone_name=zone_name,
                latitude=zone_lat,
                longitude=zone_lon,
                risk_score=score,
                risk_category=category,
                people_count=people_cnt,
                damaged_buildings=est_damaged,
                flood_severity_score=min(100.0, round(damage.flood_coverage_pct * 1.8, 2)),
                road_access_penalty=min(100.0, round(damage.blocked_roads_count * 35.0, 2)),
                facility_distance_km=nearest_fac_km,
                reasons=reasons,
                recommended_action=action,
            )
        )

    if not records:
        # Fallback single overall scene record when 0 objects detected
        score, category, reasons = compute_zone_risk_score(
            people_count=0,
            damaged_buildings=0,
            flood_coverage_pct=damage.flood_coverage_pct,
            blocked_roads_count=damage.blocked_roads_count,
            nearest_facility_km=nearest_fac_km,
            weights=weights,
        )
        records.append(
            RiskAssessmentRecord(
                id=str(uuid.uuid4()),
                session_id=session_id,
                zone_name="Overall Scene Sector",
                latitude=geo.center_lat,
                longitude=geo.center_lon,
                risk_score=score,
                risk_category=category,
                people_count=0,
                damaged_buildings=0,
                flood_severity_score=min(100.0, round(damage.flood_coverage_pct * 1.8, 2)),
                road_access_penalty=min(100.0, round(damage.blocked_roads_count * 35.0, 2)),
                facility_distance_km=nearest_fac_km,
                reasons=reasons,
                recommended_action="Continue aerial monitoring; verify flood conditions.",
            )
        )

    records.sort(key=lambda r: r.risk_score, reverse=True)
    return records


def run_risk_prioritisation_agent(state: DisasterPipelineState) -> DisasterPipelineState:
    """Execute Risk Prioritisation Agent using outputs from Agents 1-3."""
    started_perf = time.perf_counter()
    started_iso = datetime.now(timezone.utc).isoformat()
    session_id = state["session_id"]
    logs = list(state.get("agent_logs", []))

    try:
        risk_records = compute_risk_assessments(
            session_id=session_id,
            detections=state.get("detections", []),
            damage=state["damage_assessment"],
            geo=state["geospatial_summary"],
            weights=state["risk_weights"],
        )
        top = risk_records[0]
        critical_cnt = sum(1 for r in risk_records if r.risk_category == RiskCategory.CRITICAL)
        decisions = [
            f"Evaluated {len(risk_records)} sector(s); {critical_cnt} classified as CRITICAL.",
            f"Highest priority sector: {top.zone_name} (score {top.risk_score:.1f}/100 - {top.risk_category.value}).",
            "Applied configurable risk weights across people, damage, flood, road access, and proximity.",
        ]

        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Risk Prioritisation Agent",
                status=AgentStatusEnum.COMPLETED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary=f"Ranked {len(risk_records)} sectors; top risk {top.risk_category.value} ({top.risk_score:.1f}).",
                decisions=decisions,
            )
        )
        return {**state, "risk_assessments": risk_records, "agent_logs": logs}
    except Exception as exc:
        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Risk Prioritisation Agent",
                status=AgentStatusEnum.FAILED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary="Risk scoring failed.",
                decisions=[],
                error_message=str(exc),
            )
        )
        raise
