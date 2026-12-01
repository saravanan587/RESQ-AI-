"""Agent 3: Geospatial Intelligence Agent for projection, facility proximity, and road analysis."""

import time
from datetime import datetime, timezone
from typing import List

from app.agents.state import DisasterPipelineState, make_agent_log
from app.geospatial.projection import project_bbox_to_wgs84
from app.geospatial.spatial import analyze_roads_and_route, find_nearby_facilities
from app.schemas.models import (
    AgentStatusEnum,
    DetectionRecord,
    GeoreferenceStatus,
    GeospatialSummary,
)


def run_geospatial_agent(state: DisasterPipelineState) -> DisasterPipelineState:
    """Project detections to WGS84 coordinates when valid metadata exists and analyze spatial context."""
    started_perf = time.perf_counter()
    started_iso = datetime.now(timezone.utc).isoformat()
    session_id = state["session_id"]
    logs = list(state.get("agent_logs", []))
    metadata = state["camera_metadata"]
    detections: List[DetectionRecord] = list(state.get("detections", []))
    damage = state.get("damage_assessment")
    flood_pct = damage.flood_coverage_pct if damage else 0.0

    try:
        projected: List[DetectionRecord] = []
        georef_count = 0
        ungeoref_count = 0
        lats: List[float] = []
        lons: List[float] = []
        overall_status = GeoreferenceStatus.UNAVAILABLE

        for det in detections:
            lat, lon, status, note = project_bbox_to_wgs84(det.bbox, metadata)
            updated = det.model_copy(
                update={
                    "latitude": lat,
                    "longitude": lon,
                    "georef_status": status,
                    "georef_note": note,
                }
            )
            projected.append(updated)
            if lat is not None and lon is not None:
                georef_count += 1
                lats.append(lat)
                lons.append(lon)
                if status == GeoreferenceStatus.PRECISE_METADATA:
                    overall_status = GeoreferenceStatus.PRECISE_METADATA
                elif overall_status == GeoreferenceStatus.UNAVAILABLE:
                    overall_status = status
            else:
                ungeoref_count += 1

        center_lat = round(sum(lats) / len(lats), 7) if lats else metadata.latitude
        center_lon = round(sum(lons) / len(lons), 7) if lons else metadata.longitude

        # If metadata provided UAV GPS even with zero detections, still identify nearby facilities
        if center_lat is not None and center_lon is not None and metadata.altitude_m:
            if overall_status == GeoreferenceStatus.UNAVAILABLE and not detections:
                overall_status = (
                    GeoreferenceStatus.ESTIMATED_SENSOR
                    if metadata.is_simulated
                    else GeoreferenceStatus.PRECISE_METADATA
                )

        nearby = (
            find_nearby_facilities(center_lat, center_lon, max_results=5)
            if (center_lat is not None and center_lon is not None)
            else []
        )
        road_segments, _, _, _, _, _ = analyze_roads_and_route(
            center_lat, center_lon, flood_pct
        )

        if overall_status == GeoreferenceStatus.UNAVAILABLE:
            explanation = (
                "Georeferencing unavailable: UAV GPS latitude/longitude or altitude AGL metadata is missing. "
                "No arbitrary coordinates were assigned."
            )
            agent_status = AgentStatusEnum.WARNING
        else:
            explanation = (
                f"Georeferenced {georef_count} detection(s) via UTM projection "
                f"(status: {overall_status.value}). Located {len(nearby)} nearby critical facilities."
            )
            agent_status = AgentStatusEnum.COMPLETED

        decisions = [
            f"Metadata source: {metadata.source} (simulated={metadata.is_simulated}).",
            explanation,
        ]
        if nearby:
            decisions.append(
                f"Nearest critical facility: {nearby[0].name} ({nearby[0].distance_km:.2f} km)."
            )

        geo_summary = GeospatialSummary(
            session_id=session_id,
            georeferenced_count=georef_count,
            ungeoreferenced_count=ungeoref_count,
            georef_status=overall_status,
            center_lat=center_lat,
            center_lon=center_lon,
            nearby_facilities=nearby,
            affected_road_segments=road_segments,
            metadata_used=metadata,
            explanation=explanation,
        )

        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Geospatial Intelligence Agent",
                status=agent_status,
                started_perf=started_perf,
                started_iso=started_iso,
                summary=explanation,
                decisions=decisions,
            )
        )

        return {
            **state,
            "detections": projected,
            "geospatial_summary": geo_summary,
            "agent_logs": logs,
        }
    except Exception as exc:
        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Geospatial Intelligence Agent",
                status=AgentStatusEnum.FAILED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary="Geospatial projection failed.",
                decisions=[],
                error_message=str(exc),
            )
        )
        raise
