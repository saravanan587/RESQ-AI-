"""Central LangGraph multi-agent orchestrator connecting all 5 RESQ-AI agents."""

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from langgraph.graph import END, START, StateGraph

from app.agents.damage_agent import run_damage_assessment_agent
from app.agents.detection_agent import run_image_detection_agent
from app.agents.geospatial_agent import run_geospatial_agent
from app.agents.response_agent import run_response_planning_agent
from app.agents.risk_agent import run_risk_prioritisation_agent
from app.agents.state import DisasterPipelineState
from app.config import get_settings
from app.db.repository import get_risk_weights, list_resources, save_analysis_session
from app.schemas.models import (
    AnalysisSessionSummary,
    CameraMetadata,
    RiskCategory,
    SourceType,
)


def _build_workflow():
    """Compile the 5-agent sequential LangGraph StateGraph."""
    graph = StateGraph(DisasterPipelineState)
    graph.add_node("agent_1_detection", run_image_detection_agent)
    graph.add_node("agent_2_damage", run_damage_assessment_agent)
    graph.add_node("agent_3_geospatial", run_geospatial_agent)
    graph.add_node("agent_4_risk", run_risk_prioritisation_agent)
    graph.add_node("agent_5_response", run_response_planning_agent)

    graph.add_edge(START, "agent_1_detection")
    graph.add_edge("agent_1_detection", "agent_2_damage")
    graph.add_edge("agent_2_damage", "agent_3_geospatial")
    graph.add_edge("agent_3_geospatial", "agent_4_risk")
    graph.add_edge("agent_4_risk", "agent_5_response")
    graph.add_edge("agent_5_response", END)
    return graph.compile()


_COMPILED_GRAPH = _build_workflow()


def run_disaster_orchestrator(
    session_id: str,
    file_id: str,
    source_type: SourceType,
    label: str,
    input_path: Path,
    source_filename: str,
    camera_metadata: CameraMetadata,
    after_path: Optional[Path] = None,
    is_demo_data: bool = False,
    original_file_url: Optional[str] = None,
    after_file_url: Optional[str] = None,
    persist: bool = True,
) -> AnalysisSessionSummary:
    """
    Execute the full 5-agent RESQ-AI pipeline via LangGraph and persist the session.
    """
    settings = get_settings()
    settings.ensure_directories()
    t0 = time.perf_counter()

    initial_state: DisasterPipelineState = {
        "session_id": session_id,
        "file_id": file_id,
        "source_type": source_type,
        "label": label,
        "input_path": input_path,
        "after_path": after_path,
        "output_dir": settings.output_dir,
        "source_filename": source_filename,
        "camera_metadata": camera_metadata,
        "risk_weights": get_risk_weights(),
        "available_resources": list_resources(),
        "is_demo_data": is_demo_data,
        "agent_logs": [],
    }

    final_state = _COMPILED_GRAPH.invoke(initial_state)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    detections = final_state.get("detections", [])
    damage = final_state["damage_assessment"]
    geo = final_state["geospatial_summary"]
    risks = final_state.get("risk_assessments", [])
    recs = final_state.get("recommendations", [])
    logs = final_state.get("agent_logs", [])
    annotated_path = final_state.get("annotated_output_path")

    annotated_url = f"/api/files/outputs/{annotated_path.name}" if annotated_path else None

    summary = AnalysisSessionSummary(
        session_id=session_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        source_type=source_type,
        label=label,
        status="completed",
        is_demo_data=is_demo_data,
        processing_time_ms=total_ms,
        people_count=sum(1 for d in detections if d.object_class == "person"),
        vehicle_count=sum(1 for d in detections if d.object_class == "vehicle"),
        building_count=sum(1 for d in detections if d.object_class == "building"),
        damaged_buildings=damage.potentially_damaged_buildings,
        flood_coverage_pct=damage.flood_coverage_pct,
        critical_zones=sum(1 for r in risks if r.risk_category == RiskCategory.CRITICAL),
        original_file_url=original_file_url,
        annotated_file_url=annotated_url,
        after_file_url=after_file_url,
        detections=detections,
        damage_assessment=damage,
        geospatial_summary=geo,
        risk_assessments=risks,
        recommendations=recs,
        agent_logs=logs,
        frame_detections=final_state.get("frame_detections", []),
        camera_metadata=camera_metadata,
    )

    if persist:
        save_analysis_session(summary)

    return summary
