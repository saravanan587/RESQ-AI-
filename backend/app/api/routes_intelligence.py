"""Detections, agent status, risk assessment, response recommendations, and GeoJSON map endpoints."""

from typing import Optional

from fastapi import APIRouter, Query

from app.db.repository import (
    get_detections,
    get_latest_session_id,
    get_session_detail,
)
from app.geospatial.accuracy import evaluate_georeferencing_accuracy
from app.schemas.models import GeorefEvalRequest, GeorefEvalResponse
from app.services.reports import generate_map_geojson

router = APIRouter(prefix="/api", tags=["intelligence"])


@router.get("/agents/status")
def get_agents_status(session_id: Optional[str] = Query(default=None)):
    """Return execution logs and live/last-run statuses for all 5 RESQ-AI agents."""
    target_id = session_id or get_latest_session_id()
    if not target_id:
        return {
            "session_id": None,
            "agents": [
                {"agent_name": "Image Detection Agent", "status": "idle"},
                {"agent_name": "Damage Assessment Agent", "status": "idle"},
                {"agent_name": "Geospatial Intelligence Agent", "status": "idle"},
                {"agent_name": "Risk Prioritisation Agent", "status": "idle"},
                {"agent_name": "Emergency Response Planning Agent", "status": "idle"},
            ],
        }
    session = get_session_detail(target_id)
    if not session:
        return {"session_id": target_id, "agents": []}
    return {"session_id": target_id, "agents": [log.model_dump() for log in session.agent_logs]}


@router.get("/detections")
def list_detections(
    session_id: Optional[str] = Query(default=None),
    object_class: Optional[str] = Query(default=None),
):
    """Return detections for a session (defaults to latest session)."""
    records = get_detections(session_id=session_id, object_class=object_class)
    return {"count": len(records), "detections": [r.model_dump() for r in records]}


@router.get("/risk/assessment")
def get_risk_assessment(session_id: Optional[str] = Query(default=None)):
    """Return prioritized risk assessments and damage summary for a session."""
    target_id = session_id or get_latest_session_id()
    if not target_id:
        return {"session_id": None, "damage_assessment": None, "risk_assessments": []}
    session = get_session_detail(target_id)
    if not session:
        return {"session_id": target_id, "damage_assessment": None, "risk_assessments": []}
    return {
        "session_id": session.session_id,
        "damage_assessment": session.damage_assessment.model_dump() if session.damage_assessment else None,
        "risk_assessments": [r.model_dump() for r in session.risk_assessments],
    }


@router.get("/response/recommendations")
def get_response_recommendations(session_id: Optional[str] = Query(default=None)):
    """Return proposed emergency resource allocation and routing recommendations."""
    target_id = session_id or get_latest_session_id()
    if not target_id:
        return {
            "session_id": None,
            "deployment_notice": "Decision-support only; no rescue units have been deployed.",
            "recommendations": [],
        }
    session = get_session_detail(target_id)
    if not session:
        return {"session_id": target_id, "recommendations": []}
    return {
        "session_id": session.session_id,
        "deployment_notice": "Decision-support only; all allocations have status PROPOSED_NOT_DEPLOYED.",
        "recommendations": [rec.model_dump() for rec in session.recommendations],
    }


@router.get("/map/geojson")
def get_map_geojson(session_id: Optional[str] = Query(default=None)):
    """Return RFC 7946 GeoJSON FeatureCollection for the interactive Leaflet command map."""
    target_id = session_id or get_latest_session_id()
    if not target_id:
        return {"type": "FeatureCollection", "features": [], "metadata": {"session_id": None}}
    session = get_session_detail(target_id)
    if not session:
        return {"type": "FeatureCollection", "features": [], "metadata": {"session_id": target_id}}
    return generate_map_geojson(session, include_context=True)


@router.post("/geospatial/evaluate-accuracy", response_model=GeorefEvalResponse)
def evaluate_georef_accuracy(payload: GeorefEvalRequest):
    """Evaluate geodesic positional error against ground-truth coordinates (<=10m target)."""
    return evaluate_georeferencing_accuracy(payload.points)
