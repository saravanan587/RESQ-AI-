"""Typed LangGraph state definition and agent logging helper."""

import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict

import numpy as np

from app.schemas.models import (
    AgentExecutionLog,
    AgentStatusEnum,
    CameraMetadata,
    DamageAssessmentResult,
    DetectionRecord,
    EmergencyResourceItem,
    GeospatialSummary,
    ResponseRecommendation,
    RiskAssessmentRecord,
    RiskWeights,
    SourceType,
)


class DisasterPipelineState(TypedDict, total=False):
    session_id: str
    file_id: str
    source_type: SourceType
    label: str
    input_path: Path
    after_path: Optional[Path]
    output_dir: Path
    source_filename: str
    camera_metadata: CameraMetadata
    risk_weights: RiskWeights
    available_resources: List[EmergencyResourceItem]
    is_demo_data: bool

    # Intermediate outputs populated sequentially by the 5 agents
    representative_frame: Optional[np.ndarray]
    after_frame: Optional[np.ndarray]
    annotated_output_path: Optional[Path]
    detections: List[DetectionRecord]
    frame_detections: List[Dict[str, Any]]
    damage_assessment: Optional[DamageAssessmentResult]
    geospatial_summary: Optional[GeospatialSummary]
    risk_assessments: List[RiskAssessmentRecord]
    recommendations: List[ResponseRecommendation]
    agent_logs: List[AgentExecutionLog]


def make_agent_log(
    session_id: str,
    agent_name: str,
    status: AgentStatusEnum,
    started_perf: float,
    started_iso: str,
    summary: str,
    decisions: List[str],
    error_message: Optional[str] = None,
) -> AgentExecutionLog:
    """Create a standardized typed execution log entry for an agent."""
    duration_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)
    return AgentExecutionLog(
        id=str(uuid.uuid4()),
        session_id=session_id,
        agent_name=agent_name,
        status=status,
        started_at=started_iso,
        finished_at=datetime.now(timezone.utc).isoformat(),
        duration_ms=duration_ms,
        summary=summary,
        decisions=decisions,
        error_message=error_message,
    )
