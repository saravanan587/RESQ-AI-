"""Configurable risk engine weights and settings endpoints."""

from fastapi import APIRouter

from app.agents.response_agent import generate_response_plan
from app.agents.risk_agent import compute_risk_assessments
from app.db.repository import (
    get_latest_session_id,
    get_risk_weights,
    get_session_detail,
    list_resources,
    save_analysis_session,
    save_risk_weights,
)
from app.schemas.models import RiskCategory, RiskWeights

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/risk-weights", response_model=RiskWeights)
def read_risk_weights():
    """Return currently active risk prioritization weights."""
    return get_risk_weights()


@router.put("/risk-weights", response_model=RiskWeights)
def update_risk_weights(weights: RiskWeights):
    """
    Save new risk scoring weights and recalculate the latest session's risk & response
    recommendations if one exists.
    """
    saved = save_risk_weights(weights)
    latest_id = get_latest_session_id()
    if latest_id:
        session = get_session_detail(latest_id)
        if session and session.damage_assessment and session.geospatial_summary:
            new_risks = compute_risk_assessments(
                session_id=session.session_id,
                detections=session.detections,
                damage=session.damage_assessment,
                geo=session.geospatial_summary,
                weights=saved,
            )
            new_recs = generate_response_plan(
                session_id=session.session_id,
                risk_assessments=new_risks,
                damage=session.damage_assessment,
                resources=list_resources(),
            )
            updated = session.model_copy(
                update={
                    "risk_assessments": new_risks,
                    "recommendations": new_recs,
                    "critical_zones": sum(
                        1 for r in new_risks if r.risk_category == RiskCategory.CRITICAL
                    ),
                }
            )
            save_analysis_session(updated)
    return saved
