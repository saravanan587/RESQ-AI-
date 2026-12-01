"""CSV, RFC 7946 GeoJSON, and structured disaster summary / response plan exporters."""

import csv
import io
import json
from typing import Any, Dict

from app.geospatial.spatial import DEMO_FACILITIES, build_roads_gdf
from app.schemas.models import AnalysisSessionSummary


def generate_detections_csv(session: AnalysisSessionSummary) -> str:
    """Export all detections in a session as a clean CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "object_id",
            "object_class",
            "raw_label",
            "confidence",
            "bbox_x1",
            "bbox_y1",
            "bbox_x2",
            "bbox_y2",
            "latitude",
            "longitude",
            "timestamp",
            "source_file",
            "georeferencing_status",
            "model_source",
        ]
    )
    for d in session.detections:
        writer.writerow(
            [
                d.id,
                d.object_class,
                d.raw_label,
                d.confidence,
                d.bbox.x1,
                d.bbox.y1,
                d.bbox.x2,
                d.bbox.y2,
                d.latitude if d.latitude is not None else "",
                d.longitude if d.longitude is not None else "",
                d.timestamp,
                d.source_file,
                d.georef_status.value,
                d.model_source,
            ]
        )
    return output.getvalue()


def generate_map_geojson(session: AnalysisSessionSummary, include_context: bool = True) -> Dict[str, Any]:
    """
    Build an RFC 7946 compliant GeoJSON FeatureCollection with [longitude, latitude] ordering.
    Excludes detections that lack valid georeferencing (never fabricates coordinates).
    """
    features = []

    for d in session.detections:
        if d.longitude is None or d.latitude is None:
            continue
        features.append(
            {
                "type": "Feature",
                "id": d.id,
                "geometry": {
                    "type": "Point",
                    "coordinates": [d.longitude, d.latitude],
                },
                "properties": {
                    "feature_type": "detection",
                    "object_id": d.id,
                    "object_class": d.object_class,
                    "raw_label": d.raw_label,
                    "confidence": d.confidence,
                    "bbox": d.bbox.model_dump(),
                    "timestamp": d.timestamp,
                    "source_file": d.source_file,
                    "georef_status": d.georef_status.value,
                    "model_source": d.model_source,
                },
            }
        )

    for risk in session.risk_assessments:
        if risk.longitude is None or risk.latitude is None:
            continue
        features.append(
            {
                "type": "Feature",
                "id": risk.id,
                "geometry": {
                    "type": "Point",
                    "coordinates": [risk.longitude, risk.latitude],
                },
                "properties": {
                    "feature_type": "risk_zone",
                    "zone_name": risk.zone_name,
                    "risk_score": risk.risk_score,
                    "risk_category": risk.risk_category.value,
                    "people_count": risk.people_count,
                    "damaged_buildings": risk.damaged_buildings,
                    "recommended_action": risk.recommended_action,
                },
            }
        )

    if include_context:
        for fac in DEMO_FACILITIES:
            features.append(
                {
                    "type": "Feature",
                    "id": fac["facility_id"],
                    "geometry": {
                        "type": "Point",
                        "coordinates": [fac["longitude"], fac["latitude"]],
                    },
                    "properties": {
                        "feature_type": "facility",
                        "facility_type": fac["facility_type"],
                        "name": fac["name"],
                        "capacity": fac["capacity"],
                        "status": fac["status"],
                        "is_demo_data": True,
                    },
                }
            )

        roads_gdf = build_roads_gdf(session.flood_coverage_pct)
        for _, row in roads_gdf.iterrows():
            coords = [[float(lon), float(lat)] for lon, lat in row.geometry.coords]
            features.append(
                {
                    "type": "Feature",
                    "id": str(row["road_id"]),
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coords,
                    },
                    "properties": {
                        "feature_type": "road_segment",
                        "name": str(row["name"]),
                        "highway": str(row["highway"]),
                        "access_status": str(row["access_status"]),
                        "is_demo_data": True,
                    },
                }
            )

    return {
        "type": "FeatureCollection",
        "metadata": {
            "session_id": session.session_id,
            "generated_at": session.created_at,
            "georeferenced_detections": sum(
                1 for d in session.detections if d.latitude is not None and d.longitude is not None
            ),
            "ungeoreferenced_detections": sum(
                1 for d in session.detections if d.latitude is None or d.longitude is None
            ),
            "is_demo_data": session.is_demo_data,
        },
        "features": features,
    }


def generate_summary_report(session: AnalysisSessionSummary) -> Dict[str, Any]:
    """Compile a structured disaster assessment summary and decision-support emergency plan."""
    return {
        "report_title": "RESQ-AI Disaster Assessment & Emergency Response Decision-Support Plan",
        "disclaimer": (
            "Decision-support output only. Heuristic damage/risk scores require human verification. "
            "Proposed resource allocations have NOT been automatically deployed."
        ),
        "session": {
            "session_id": session.session_id,
            "created_at": session.created_at,
            "label": session.label,
            "source_type": session.source_type.value,
            "is_demo_data": session.is_demo_data,
            "processing_time_ms": session.processing_time_ms,
        },
        "detection_totals": {
            "people": session.people_count,
            "vehicles": session.vehicle_count,
            "buildings": session.building_count,
            "potentially_damaged_buildings": session.damaged_buildings,
            "total_detections": len(session.detections),
        },
        "damage_assessment": session.damage_assessment.model_dump()
        if session.damage_assessment
        else None,
        "geospatial_summary": session.geospatial_summary.model_dump()
        if session.geospatial_summary
        else None,
        "risk_prioritisation": [r.model_dump() for r in session.risk_assessments],
        "emergency_response_plan": [rec.model_dump() for rec in session.recommendations],
        "agent_execution_logs": [log.model_dump() for log in session.agent_logs],
    }


def generate_response_plan_markdown(session: AnalysisSessionSummary) -> str:
    """Format an operator-readable Markdown emergency response action plan."""
    lines = [
        f"# RESQ-AI Emergency Response Plan — {session.label}",
        "",
        f"- **Session ID:** `{session.session_id}`",
        f"- **Timestamp:** {session.created_at}",
        f"- **Source Type:** `{session.source_type.value}`",
        f"- **Demonstration Data:** {'Yes (Clearly Labeled Sample)' if session.is_demo_data else 'No (User Uploaded Media)'}",
        "",
        "> **Decision-Support Notice:** All resource allocations below are **PROPOSED_NOT_DEPLOYED**. "
        "Heuristic severity and risk scores require command verification prior to dispatch.",
        "",
        "## 1. Situation Overview",
        f"- Detected People: **{session.people_count}**",
        f"- Detected Vehicles: **{session.vehicle_count}**",
        f"- Buildings Observed: **{session.building_count}** (Potentially Flood-Impacted: **{session.damaged_buildings}**)",
        f"- Estimated Flood Coverage: **{session.flood_coverage_pct:.1f}%**",
        "",
        "## 2. Prioritized Risk Sectors",
    ]
    for r in session.risk_assessments:
        coords = f"({r.latitude}, {r.longitude})" if r.latitude is not None else "Georeferencing unavailable"
        lines.append(
            f"- **{r.zone_name}** — `{r.risk_category.value}` (Score: **{r.risk_score:.1f}/100**) | Coords: {coords}"
        )
        lines.append(f"  - Recommended Action: {r.recommended_action}")
        for reason in r.reasons:
            lines.append(f"  - Rationale: {reason}")

    lines.append("")
    lines.append("## 3. Proposed Resource Allocations & Routes")
    if not session.recommendations:
        lines.append("- No active resource dispatch proposed for this scene.")
    else:
        for rec in session.recommendations:
            lines.append(
                f"- **{rec.zone_name}** [{rec.priority.value}]: Propose **{rec.quantity}x {rec.resource_type}** "
                f"(Status: `{rec.deployment_status}`)"
            )
            lines.append(f"  - Reason: {rec.reason}")
            lines.append(f"  - Suggested Route: {rec.suggested_route}")
            if rec.nearest_hospital:
                lines.append(f"  - Nearest Hospital: {rec.nearest_hospital}")
            if rec.nearest_shelter:
                lines.append(f"  - Nearest Shelter: {rec.nearest_shelter}")

    lines.append("")
    return "\n".join(lines)
