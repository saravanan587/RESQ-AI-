"""Agent 1: Image & Video Detection Agent powered by singleton YOLOv8."""

import time
from datetime import datetime, timezone
from pathlib import Path

import cv2

from app.agents.state import DisasterPipelineState, make_agent_log
from app.cv.detector import YOLODetector
from app.cv.video_processor import process_video_file
from app.schemas.models import AgentStatusEnum, SourceType


def run_image_detection_agent(state: DisasterPipelineState) -> DisasterPipelineState:
    """Detect people, vehicles, and structural footprints on uploaded imagery or drone video."""
    started_perf = time.perf_counter()
    started_iso = datetime.now(timezone.utc).isoformat()
    session_id = state["session_id"]
    file_id = state["file_id"]
    input_path = state["input_path"]
    output_dir = state["output_dir"]
    source_file = state["source_filename"]
    source_type = state["source_type"]
    logs = list(state.get("agent_logs", []))

    detector = YOLODetector.get_instance()

    try:
        if source_type == SourceType.DRONE_VIDEO:
            output_base = output_dir / f"{session_id}_annotated"
            detections, frame_summaries, final_video_path, rep_frame = process_video_file(
                video_path=input_path,
                output_base_path=output_base,
                session_id=session_id,
                file_id=file_id,
                source_file=source_file,
            )
            annotated_path = final_video_path
            after_frame = None
        else:
            # For before/after pairs, run primary object detection on the post-disaster ("after") image if provided
            target_path = state.get("after_path") or input_path
            annotated_path = output_dir / f"{session_id}_annotated.jpg"
            detections, rep_frame = detector.detect_image_file(
                image_path=target_path,
                output_path=annotated_path,
                session_id=session_id,
                file_id=file_id,
                source_file=source_file,
            )
            frame_summaries = []
            after_frame = cv2.imread(str(input_path)) if state.get("after_path") else None

        counts = {"person": 0, "vehicle": 0, "building": 0}
        model_sources = set()
        for det in detections:
            counts[det.object_class] = counts.get(det.object_class, 0) + 1
            model_sources.add(det.model_source)

        decisions = [
            f"Processed {source_type.value} '{source_file}' using detector sources: {sorted(model_sources) or ['none']}",
            f"Detected {counts['person']} person(s), {counts['vehicle']} vehicle(s), {counts['building']} building footprint(s).",
            f"Saved annotated artifact to '{annotated_path.name}'.",
        ]
        if frame_summaries:
            decisions.append(f"Sampled {len(frame_summaries)} video frames for temporal tracking.")

        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Image Detection Agent",
                status=AgentStatusEnum.COMPLETED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary=f"Detected {len(detections)} object(s) across {source_type.value}.",
                decisions=decisions,
            )
        )

        return {
            **state,
            "detections": detections,
            "frame_detections": frame_summaries,
            "annotated_output_path": annotated_path,
            "representative_frame": rep_frame,
            "after_frame": after_frame,
            "agent_logs": logs,
        }
    except Exception as exc:
        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Image Detection Agent",
                status=AgentStatusEnum.FAILED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary="Object detection failed.",
                decisions=[],
                error_message=str(exc),
            )
        )
        raise
