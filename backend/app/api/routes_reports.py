"""Downloadable CSV, GeoJSON, Summary JSON, and Markdown response plan report endpoints."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import JSONResponse, Response

from app.db.repository import get_latest_session_id, get_session_detail
from app.services.reports import (
    generate_detections_csv,
    generate_map_geojson,
    generate_response_plan_markdown,
    generate_summary_report,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _resolve_session(session_id: Optional[str]):
    target_id = session_id or get_latest_session_id()
    if not target_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analysis session available for report generation.",
        )
    session = get_session_detail(target_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested analysis session not found.",
        )
    return session


@router.get("/csv")
def export_csv(session_id: Optional[str] = Query(default=None)):
    """Download detection records as CSV."""
    session = _resolve_session(session_id)
    csv_text = generate_detections_csv(session)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="resq_detections_{session.session_id[:8]}.csv"'
        },
    )


@router.get("/geojson")
def export_geojson(session_id: Optional[str] = Query(default=None)):
    """Download georeferenced detections and spatial context as GeoJSON."""
    session = _resolve_session(session_id)
    geojson_data = generate_map_geojson(session, include_context=True)
    return JSONResponse(
        content=geojson_data,
        media_type="application/geo+json",
        headers={
            "Content-Disposition": f'attachment; filename="resq_map_{session.session_id[:8]}.geojson"'
        },
    )


@router.get("/summary")
def export_summary(session_id: Optional[str] = Query(default=None)):
    """Return structured JSON disaster assessment summary."""
    session = _resolve_session(session_id)
    return generate_summary_report(session)


@router.get("/plan")
def export_response_plan_md(session_id: Optional[str] = Query(default=None)):
    """Download Markdown emergency response plan."""
    session = _resolve_session(session_id)
    md_text = generate_response_plan_markdown(session)
    return Response(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="resq_response_plan_{session.session_id[:8]}.md"'
        },
    )
