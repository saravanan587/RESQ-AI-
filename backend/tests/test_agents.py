"""End-to-end LangGraph 5-agent orchestration workflow tests."""

from app.agents.orchestrator import run_disaster_orchestrator
from app.schemas.models import CameraMetadata, GeoreferenceStatus, SourceType
from app.services.demo_data import ensure_sample_assets


def test_five_agent_orchestrator_end_to_end_with_before_after(isolated_env):
    assets = ensure_sample_assets()
    meta = CameraMetadata(
        latitude=13.0785,
        longitude=80.2685,
        altitude_m=85.0,
        gimbal_pitch_deg=-80.0,
        yaw_deg=15.0,
        focal_length_mm=24.0,
        sensor_width_mm=36.0,
        is_simulated=True,
        source="demo_simulated",
    )
    summary = run_disaster_orchestrator(
        session_id="orch-test-1",
        file_id="file-test-1",
        source_type=SourceType.BEFORE_AFTER_PAIR,
        label="Orchestrator Test Pair",
        input_path=assets["before"],
        after_path=assets["after"],
        source_filename="demo_flood_after.jpg",
        camera_metadata=meta,
        is_demo_data=True,
    )

    assert summary.status == "completed"
    assert len(summary.agent_logs) == 5
    agent_names = [log.agent_name for log in summary.agent_logs]
    assert agent_names == [
        "Image Detection Agent",
        "Damage Assessment Agent",
        "Geospatial Intelligence Agent",
        "Risk Prioritisation Agent",
        "Emergency Response Planning Agent",
    ]
    assert summary.damage_assessment is not None
    assert summary.damage_assessment.before_after_change_pct is not None
    assert summary.damage_assessment.flood_coverage_pct > 15.0
    assert summary.geospatial_summary is not None
    assert summary.geospatial_summary.georef_status != GeoreferenceStatus.UNAVAILABLE
    assert len(summary.risk_assessments) >= 1
    assert len(summary.recommendations) >= 1


def test_orchestrator_without_metadata_marks_georef_unavailable(isolated_env):
    assets = ensure_sample_assets()
    meta = CameraMetadata(source="none", is_simulated=False)
    summary = run_disaster_orchestrator(
        session_id="orch-test-nometa",
        file_id="file-test-nometa",
        source_type=SourceType.DRONE_IMAGE,
        label="No Metadata Test",
        input_path=assets["after"],
        source_filename="demo_flood_after.jpg",
        camera_metadata=meta,
        is_demo_data=False,
    )
    assert summary.geospatial_summary is not None
    assert summary.geospatial_summary.georef_status == GeoreferenceStatus.UNAVAILABLE
    assert all(d.latitude is None and d.longitude is None for d in summary.detections)
