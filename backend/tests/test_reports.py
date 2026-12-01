"""CSV, RFC 7946 GeoJSON, and Markdown report generation tests."""

import csv
import io

from app.schemas.models import (
    AnalysisSessionSummary,
    BoundingBox,
    DetectionRecord,
    GeoreferenceStatus,
    SourceType,
)
from app.services.reports import (
    generate_detections_csv,
    generate_map_geojson,
    generate_response_plan_markdown,
)


def _sample_session() -> AnalysisSessionSummary:
    return AnalysisSessionSummary(
        session_id="rep-sess-1",
        created_at="2026-12-01T00:00:00Z",
        source_type=SourceType.DRONE_IMAGE,
        label="Report Test",
        status="completed",
        processing_time_ms=120.0,
        people_count=1,
        vehicle_count=0,
        building_count=0,
        damaged_buildings=0,
        flood_coverage_pct=25.0,
        critical_zones=0,
        detections=[
            DetectionRecord(
                id="det-1",
                session_id="rep-sess-1",
                file_id="f-1",
                object_class="person",
                raw_label="person",
                confidence=0.91,
                bbox=BoundingBox(x1=10, y1=20, x2=50, y2=100),
                latitude=13.0785,
                longitude=80.2685,
                georef_status=GeoreferenceStatus.PRECISE_METADATA,
                timestamp="2026-12-01T00:00:00Z",
                source_file="drone.jpg",
            ),
            DetectionRecord(
                id="det-2",
                session_id="rep-sess-1",
                file_id="f-1",
                object_class="vehicle",
                raw_label="car",
                confidence=0.80,
                bbox=BoundingBox(x1=100, y1=120, x2=180, y2=190),
                latitude=None,
                longitude=None,
                georef_status=GeoreferenceStatus.UNAVAILABLE,
                timestamp="2026-12-01T00:00:00Z",
                source_file="drone.jpg",
            ),
        ],
    )


def test_csv_export_contains_expected_headers_and_rows():
    session = _sample_session()
    csv_text = generate_detections_csv(session)
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0][0] == "object_id"
    assert "georeferencing_status" in rows[0]
    assert len(rows) == 3
    assert rows[1][0] == "det-1"
    assert rows[1][8] == "13.0785"


def test_geojson_uses_lon_lat_ordering_and_excludes_ungeoreferenced():
    session = _sample_session()
    gj = generate_map_geojson(session, include_context=False)
    assert gj["type"] == "FeatureCollection"
    assert len(gj["features"]) == 1
    coords = gj["features"][0]["geometry"]["coordinates"]
    # RFC 7946 requires [longitude, latitude]
    assert coords == [80.2685, 13.0785]


def test_markdown_plan_contains_decision_support_disclaimer():
    session = _sample_session()
    md = generate_response_plan_markdown(session)
    assert "PROPOSED_NOT_DEPLOYED" in md
    assert "Report Test" in md
