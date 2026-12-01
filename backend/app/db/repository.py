"""Typed SQLite repository functions for sessions, detections, risk, and resources."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.db.database import db_session
from app.schemas.models import (
    AgentExecutionLog,
    AgentStatusEnum,
    AnalysisSessionSummary,
    BoundingBox,
    CameraMetadata,
    DamageAssessmentResult,
    DetectionRecord,
    EmergencyResourceItem,
    GeoreferenceStatus,
    GeospatialSummary,
    ResponseRecommendation,
    RiskAssessmentRecord,
    RiskCategory,
    RiskWeights,
    SourceType,
)


def create_pending_session(
    session_id: str,
    source_type: SourceType,
    label: str,
    is_demo_data: bool = False,
    db_path: Optional[Path] = None,
) -> None:
    """Insert an initial 'processing' analysis_sessions row so child file metadata satisfies FK constraints."""
    now = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO analysis_sessions (
                session_id, created_at, source_type, label, status, is_demo_data
            ) VALUES (?, ?, ?, ?, 'processing', ?)
            """,
            (session_id, now, source_type.value, label, 1 if is_demo_data else 0),
        )


def save_uploaded_file_metadata(
    file_id: str,
    session_id: str,
    original_filename: str,
    stored_filename: str,
    stored_path: str,
    content_type: str,
    media_kind: str,
    file_size_bytes: int,
    sha256_hash: str,
    db_path: Optional[Path] = None,
) -> None:
    """Persist validated file metadata without storing file binaries in SQLite."""
    now = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO uploaded_files
            (id, session_id, original_filename, stored_filename, stored_path, content_type, media_kind, file_size_bytes, sha256_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                file_id,
                session_id,
                original_filename,
                stored_filename,
                stored_path,
                content_type,
                media_kind,
                file_size_bytes,
                sha256_hash,
                now,
            ),
        )


def save_analysis_session(summary: AnalysisSessionSummary, db_path: Optional[Path] = None) -> None:
    """Persist an analysis session and all derived detections, logs, and recommendations."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO analysis_sessions (
                session_id, created_at, source_type, label, status, is_demo_data,
                processing_time_ms, people_count, vehicle_count, building_count,
                damaged_buildings, flood_coverage_pct, critical_zones,
                original_file_url, annotated_file_url, after_file_url,
                camera_metadata_json, frame_detections_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                summary.session_id,
                summary.created_at,
                summary.source_type.value,
                summary.label,
                summary.status,
                1 if summary.is_demo_data else 0,
                summary.processing_time_ms,
                summary.people_count,
                summary.vehicle_count,
                summary.building_count,
                summary.damaged_buildings,
                summary.flood_coverage_pct,
                summary.critical_zones,
                summary.original_file_url,
                summary.annotated_file_url,
                summary.after_file_url,
                summary.camera_metadata.model_dump_json() if summary.camera_metadata else None,
                json.dumps(summary.frame_detections),
            ),
        )

        # Clear child records before re-inserting if updating
        for table in (
            "detections",
            "agent_execution_logs",
            "damage_assessments",
            "geospatial_summaries",
            "risk_assessments",
            "response_recommendations",
        ):
            conn.execute(f"DELETE FROM {table} WHERE session_id = ?", (summary.session_id,))

        if summary.detections:
            conn.executemany(
                """
                INSERT INTO detections (
                    id, session_id, file_id, object_class, raw_label, confidence,
                    x1, y1, x2, y2, frame_index, video_timestamp_sec,
                    latitude, longitude, georef_status, georef_note,
                    timestamp, source_file, model_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        d.id,
                        d.session_id,
                        d.file_id,
                        d.object_class,
                        d.raw_label,
                        d.confidence,
                        d.bbox.x1,
                        d.bbox.y1,
                        d.bbox.x2,
                        d.bbox.y2,
                        d.frame_index,
                        d.video_timestamp_sec,
                        d.latitude,
                        d.longitude,
                        d.georef_status.value,
                        d.georef_note,
                        d.timestamp,
                        d.source_file,
                        d.model_source,
                    )
                    for d in summary.detections
                ],
            )

        if summary.agent_logs:
            conn.executemany(
                """
                INSERT INTO agent_execution_logs (
                    id, session_id, agent_name, status, started_at, finished_at,
                    duration_ms, summary, decisions_json, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        log.id,
                        log.session_id,
                        log.agent_name,
                        log.status.value,
                        log.started_at,
                        log.finished_at,
                        log.duration_ms,
                        log.summary,
                        json.dumps(log.decisions),
                        log.error_message,
                    )
                    for log in summary.agent_logs
                ],
            )

        if summary.damage_assessment:
            da = summary.damage_assessment
            conn.execute(
                """
                INSERT INTO damage_assessments (
                    session_id, flood_coverage_pct, flood_severity,
                    potentially_damaged_buildings, total_buildings_observed,
                    blocked_roads_count, blocked_road_names_json,
                    before_after_change_pct, damage_severity_score,
                    model_vs_heuristic_note, explanations_json, is_simulated_baseline
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    da.session_id,
                    da.flood_coverage_pct,
                    da.flood_severity,
                    da.potentially_damaged_buildings,
                    da.total_buildings_observed,
                    da.blocked_roads_count,
                    json.dumps(da.blocked_road_names),
                    da.before_after_change_pct,
                    da.damage_severity_score,
                    da.model_vs_heuristic_note,
                    json.dumps(da.explanations),
                    1 if da.is_simulated_baseline else 0,
                ),
            )

        if summary.geospatial_summary:
            conn.execute(
                "INSERT INTO geospatial_summaries (session_id, summary_json) VALUES (?, ?)",
                (summary.session_id, summary.geospatial_summary.model_dump_json()),
            )

        if summary.risk_assessments:
            conn.executemany(
                """
                INSERT INTO risk_assessments (
                    id, session_id, zone_name, latitude, longitude, risk_score,
                    risk_category, people_count, damaged_buildings,
                    flood_severity_score, road_access_penalty, facility_distance_km,
                    reasons_json, recommended_action
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r.id,
                        r.session_id,
                        r.zone_name,
                        r.latitude,
                        r.longitude,
                        r.risk_score,
                        r.risk_category.value,
                        r.people_count,
                        r.damaged_buildings,
                        r.flood_severity_score,
                        r.road_access_penalty,
                        r.facility_distance_km,
                        json.dumps(r.reasons),
                        r.recommended_action,
                    )
                    for r in summary.risk_assessments
                ],
            )

        if summary.recommendations:
            conn.executemany(
                """
                INSERT INTO response_recommendations (
                    id, session_id, zone_name, priority, resource_type, quantity,
                    reason, suggested_route, nearest_hospital, nearest_shelter,
                    route_distance_km, route_coordinates_json, deployment_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        rec.id,
                        rec.session_id,
                        rec.zone_name,
                        rec.priority.value,
                        rec.resource_type,
                        rec.quantity,
                        rec.reason,
                        rec.suggested_route,
                        rec.nearest_hospital,
                        rec.nearest_shelter,
                        rec.route_distance_km,
                        json.dumps(rec.route_coordinates),
                        rec.deployment_status,
                    )
                    for rec in summary.recommendations
                ],
            )


def list_sessions(limit: int = 25, db_path: Optional[Path] = None) -> List[AnalysisSessionSummary]:
    """Return recent analysis sessions without loading full heavy child lists unless requested."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM analysis_sessions ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            AnalysisSessionSummary(
                session_id=row["session_id"],
                created_at=row["created_at"],
                source_type=SourceType(row["source_type"]),
                label=row["label"],
                status=row["status"],
                is_demo_data=bool(row["is_demo_data"]),
                processing_time_ms=row["processing_time_ms"],
                people_count=row["people_count"],
                vehicle_count=row["vehicle_count"],
                building_count=row["building_count"],
                damaged_buildings=row["damaged_buildings"],
                flood_coverage_pct=row["flood_coverage_pct"],
                critical_zones=row["critical_zones"],
                original_file_url=row["original_file_url"],
                annotated_file_url=row["annotated_file_url"],
                after_file_url=row["after_file_url"],
            )
            for row in rows
        ]


def get_session_detail(session_id: str, db_path: Optional[Path] = None) -> Optional[AnalysisSessionSummary]:
    """Load a complete analysis session with all agent outputs."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analysis_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return None

        det_rows = conn.execute(
            "SELECT * FROM detections WHERE session_id = ?",
            (session_id,),
        ).fetchall()
        detections = [
            DetectionRecord(
                id=d["id"],
                session_id=d["session_id"],
                file_id=d["file_id"],
                object_class=d["object_class"],
                raw_label=d["raw_label"],
                confidence=d["confidence"],
                bbox=BoundingBox(x1=d["x1"], y1=d["y1"], x2=d["x2"], y2=d["y2"]),
                frame_index=d["frame_index"],
                video_timestamp_sec=d["video_timestamp_sec"],
                latitude=d["latitude"],
                longitude=d["longitude"],
                georef_status=GeoreferenceStatus(d["georef_status"]),
                georef_note=d["georef_note"],
                timestamp=d["timestamp"],
                source_file=d["source_file"],
                model_source=d["model_source"],
            )
            for d in det_rows
        ]

        log_rows = conn.execute(
            "SELECT * FROM agent_execution_logs WHERE session_id = ? ORDER BY started_at ASC",
            (session_id,),
        ).fetchall()
        agent_logs = [
            AgentExecutionLog(
                id=l["id"],
                session_id=l["session_id"],
                agent_name=l["agent_name"],
                status=AgentStatusEnum(l["status"]),
                started_at=l["started_at"],
                finished_at=l["finished_at"],
                duration_ms=l["duration_ms"],
                summary=l["summary"],
                decisions=json.loads(l["decisions_json"]),
                error_message=l["error_message"],
            )
            for l in log_rows
        ]

        da_row = conn.execute(
            "SELECT * FROM damage_assessments WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        damage_assessment = (
            DamageAssessmentResult(
                session_id=da_row["session_id"],
                flood_coverage_pct=da_row["flood_coverage_pct"],
                flood_severity=da_row["flood_severity"],
                potentially_damaged_buildings=da_row["potentially_damaged_buildings"],
                total_buildings_observed=da_row["total_buildings_observed"],
                blocked_roads_count=da_row["blocked_roads_count"],
                blocked_road_names=json.loads(da_row["blocked_road_names_json"]),
                before_after_change_pct=da_row["before_after_change_pct"],
                damage_severity_score=da_row["damage_severity_score"],
                model_vs_heuristic_note=da_row["model_vs_heuristic_note"],
                explanations=json.loads(da_row["explanations_json"]),
                is_simulated_baseline=bool(da_row["is_simulated_baseline"]),
            )
            if da_row
            else None
        )

        geo_row = conn.execute(
            "SELECT summary_json FROM geospatial_summaries WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        geospatial_summary = (
            GeospatialSummary.model_validate_json(geo_row["summary_json"])
            if geo_row
            else None
        )

        risk_rows = conn.execute(
            "SELECT * FROM risk_assessments WHERE session_id = ? ORDER BY risk_score DESC",
            (session_id,),
        ).fetchall()
        risk_assessments = [
            RiskAssessmentRecord(
                id=r["id"],
                session_id=r["session_id"],
                zone_name=r["zone_name"],
                latitude=r["latitude"],
                longitude=r["longitude"],
                risk_score=r["risk_score"],
                risk_category=RiskCategory(r["risk_category"]),
                people_count=r["people_count"],
                damaged_buildings=r["damaged_buildings"],
                flood_severity_score=r["flood_severity_score"],
                road_access_penalty=r["road_access_penalty"],
                facility_distance_km=r["facility_distance_km"],
                reasons=json.loads(r["reasons_json"]),
                recommended_action=r["recommended_action"],
            )
            for r in risk_rows
        ]

        rec_rows = conn.execute(
            "SELECT * FROM response_recommendations WHERE session_id = ?",
            (session_id,),
        ).fetchall()
        recommendations = [
            ResponseRecommendation(
                id=rec["id"],
                session_id=rec["session_id"],
                zone_name=rec["zone_name"],
                priority=RiskCategory(rec["priority"]),
                resource_type=rec["resource_type"],
                quantity=rec["quantity"],
                reason=rec["reason"],
                suggested_route=rec["suggested_route"],
                nearest_hospital=rec["nearest_hospital"],
                nearest_shelter=rec["nearest_shelter"],
                route_distance_km=rec["route_distance_km"],
                route_coordinates=json.loads(rec["route_coordinates_json"]),
                deployment_status=rec["deployment_status"],
            )
            for rec in rec_rows
        ]

        return AnalysisSessionSummary(
            session_id=row["session_id"],
            created_at=row["created_at"],
            source_type=SourceType(row["source_type"]),
            label=row["label"],
            status=row["status"],
            is_demo_data=bool(row["is_demo_data"]),
            processing_time_ms=row["processing_time_ms"],
            people_count=row["people_count"],
            vehicle_count=row["vehicle_count"],
            building_count=row["building_count"],
            damaged_buildings=row["damaged_buildings"],
            flood_coverage_pct=row["flood_coverage_pct"],
            critical_zones=row["critical_zones"],
            original_file_url=row["original_file_url"],
            annotated_file_url=row["annotated_file_url"],
            after_file_url=row["after_file_url"],
            detections=detections,
            damage_assessment=damage_assessment,
            geospatial_summary=geospatial_summary,
            risk_assessments=risk_assessments,
            recommendations=recommendations,
            agent_logs=agent_logs,
            frame_detections=json.loads(row["frame_detections_json"]) if row["frame_detections_json"] else [],
            camera_metadata=(
                CameraMetadata.model_validate_json(row["camera_metadata_json"])
                if row["camera_metadata_json"]
                else None
            ),
        )


def get_latest_session_id(db_path: Optional[Path] = None) -> Optional[str]:
    """Return the most recent session ID, if any."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT session_id FROM analysis_sessions ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        return row["session_id"] if row else None


def get_detections(
    session_id: Optional[str] = None,
    object_class: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> List[DetectionRecord]:
    """Fetch detections filtered optionally by session_id and object_class."""
    target_session = session_id or get_latest_session_id(db_path)
    if not target_session:
        return []
    query = "SELECT * FROM detections WHERE session_id = ?"
    params: List[Any] = [target_session]
    if object_class:
        query += " AND object_class = ?"
        params.append(object_class)
    with db_session(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
        return [
            DetectionRecord(
                id=d["id"],
                session_id=d["session_id"],
                file_id=d["file_id"],
                object_class=d["object_class"],
                raw_label=d["raw_label"],
                confidence=d["confidence"],
                bbox=BoundingBox(x1=d["x1"], y1=d["y1"], x2=d["x2"], y2=d["y2"]),
                frame_index=d["frame_index"],
                video_timestamp_sec=d["video_timestamp_sec"],
                latitude=d["latitude"],
                longitude=d["longitude"],
                georef_status=GeoreferenceStatus(d["georef_status"]),
                georef_note=d["georef_note"],
                timestamp=d["timestamp"],
                source_file=d["source_file"],
                model_source=d["model_source"],
            )
            for d in rows
        ]


def list_resources(db_path: Optional[Path] = None) -> List[EmergencyResourceItem]:
    """Return all configured emergency resources."""
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM emergency_resources ORDER BY resource_type ASC").fetchall()
        return [
            EmergencyResourceItem(
                id=r["id"],
                resource_type=r["resource_type"],
                name=r["name"],
                total_available=r["total_available"],
                allocated_proposed=r["allocated_proposed"],
                unit=r["unit"],
                base_location=r["base_location"],
                latitude=r["latitude"],
                longitude=r["longitude"],
                is_demo_data=bool(r["is_demo_data"]),
            )
            for r in rows
        ]


def update_resource_quantity(
    resource_id: str, total_available: int, db_path: Optional[Path] = None
) -> Optional[EmergencyResourceItem]:
    """Update available quantity for a configured emergency resource."""
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE emergency_resources SET total_available = ? WHERE id = ?",
            (total_available, resource_id),
        )
        row = conn.execute(
            "SELECT * FROM emergency_resources WHERE id = ?", (resource_id,)
        ).fetchone()
        if not row:
            return None
        return EmergencyResourceItem(
            id=row["id"],
            resource_type=row["resource_type"],
            name=row["name"],
            total_available=row["total_available"],
            allocated_proposed=row["allocated_proposed"],
            unit=row["unit"],
            base_location=row["base_location"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            is_demo_data=bool(row["is_demo_data"]),
        )


def get_risk_weights(db_path: Optional[Path] = None) -> RiskWeights:
    """Retrieve persisted risk scoring weights or defaults from settings."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT value_json FROM app_settings WHERE key = 'risk_weights'"
        ).fetchone()
        if row:
            return RiskWeights.model_validate_json(row["value_json"])
    settings = get_settings()
    return RiskWeights(
        people=settings.risk_weight_people,
        damage=settings.risk_weight_damage,
        flood=settings.risk_weight_flood,
        road_access=settings.risk_weight_road_access,
        facility_proximity=settings.risk_weight_facility_proximity,
    )


def save_risk_weights(weights: RiskWeights, db_path: Optional[Path] = None) -> RiskWeights:
    """Persist custom risk scoring weights."""
    now = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value_json, updated_at)
            VALUES ('risk_weights', ?, ?)
            """,
            (weights.model_dump_json(), now),
        )
    return weights
