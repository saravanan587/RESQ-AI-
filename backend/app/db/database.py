"""SQLite database connection and schema initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import get_settings

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS analysis_sessions (
    session_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    source_type TEXT NOT NULL,
    label TEXT NOT NULL,
    status TEXT NOT NULL,
    is_demo_data INTEGER NOT NULL DEFAULT 0,
    processing_time_ms REAL NOT NULL DEFAULT 0.0,
    people_count INTEGER NOT NULL DEFAULT 0,
    vehicle_count INTEGER NOT NULL DEFAULT 0,
    building_count INTEGER NOT NULL DEFAULT 0,
    damaged_buildings INTEGER NOT NULL DEFAULT 0,
    flood_coverage_pct REAL NOT NULL DEFAULT 0.0,
    critical_zones INTEGER NOT NULL DEFAULT 0,
    original_file_url TEXT,
    annotated_file_url TEXT,
    after_file_url TEXT,
    camera_metadata_json TEXT,
    frame_detections_json TEXT
);

CREATE TABLE IF NOT EXISTS uploaded_files (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    stored_filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    content_type TEXT NOT NULL,
    media_kind TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    sha256_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detections (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    file_id TEXT NOT NULL,
    object_class TEXT NOT NULL,
    raw_label TEXT NOT NULL,
    confidence REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    x2 REAL NOT NULL,
    y2 REAL NOT NULL,
    frame_index INTEGER,
    video_timestamp_sec REAL,
    latitude REAL,
    longitude REAL,
    georef_status TEXT NOT NULL,
    georef_note TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    source_file TEXT NOT NULL,
    model_source TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_execution_logs (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    summary TEXT NOT NULL,
    decisions_json TEXT NOT NULL,
    error_message TEXT,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS damage_assessments (
    session_id TEXT PRIMARY KEY,
    flood_coverage_pct REAL NOT NULL,
    flood_severity TEXT NOT NULL,
    potentially_damaged_buildings INTEGER NOT NULL,
    total_buildings_observed INTEGER NOT NULL,
    blocked_roads_count INTEGER NOT NULL,
    blocked_road_names_json TEXT NOT NULL,
    before_after_change_pct REAL,
    damage_severity_score REAL NOT NULL,
    model_vs_heuristic_note TEXT NOT NULL,
    explanations_json TEXT NOT NULL,
    is_simulated_baseline INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS geospatial_summaries (
    session_id TEXT PRIMARY KEY,
    summary_json TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS risk_assessments (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    zone_name TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    risk_score REAL NOT NULL,
    risk_category TEXT NOT NULL,
    people_count INTEGER NOT NULL,
    damaged_buildings INTEGER NOT NULL,
    flood_severity_score REAL NOT NULL,
    road_access_penalty REAL NOT NULL,
    facility_distance_km REAL,
    reasons_json TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS emergency_resources (
    id TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    name TEXT NOT NULL,
    total_available INTEGER NOT NULL,
    allocated_proposed INTEGER NOT NULL DEFAULT 0,
    unit TEXT NOT NULL,
    base_location TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    is_demo_data INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS response_recommendations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    zone_name TEXT NOT NULL,
    priority TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    reason TEXT NOT NULL,
    suggested_route TEXT NOT NULL,
    nearest_hospital TEXT,
    nearest_shelter TEXT,
    route_distance_km REAL,
    route_coordinates_json TEXT NOT NULL,
    deployment_status TEXT NOT NULL DEFAULT 'PROPOSED_NOT_DEPLOYED',
    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_detections_session ON detections(session_id);
CREATE INDEX IF NOT EXISTS idx_risk_session ON risk_assessments(session_id);
CREATE INDEX IF NOT EXISTS idx_logs_session ON agent_execution_logs(session_id);
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection."""
    target = db_path or get_settings().database_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager handling commit and rollback cleanly."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Initialize SQLite schema and seed default demonstration resources if empty."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        count = conn.execute("SELECT COUNT(*) FROM emergency_resources").fetchone()[0]
        if count == 0:
            seed_resources = [
                ("res-team-1", "rescue_teams", "Swift Water Rescue Squads (Demo)", 6, 0, "teams", "Central Emergency Depot", 13.0840, 80.2705, 1),
                ("res-amb-1", "ambulances", "ALS Emergency Ambulances (Demo)", 10, 0, "vehicles", "General Trauma Staging", 13.0812, 80.2760, 1),
                ("res-boat-1", "boats", "Inflatable Flood Rescue Boats (Demo)", 12, 0, "boats", "Riverfront Marina Staging", 13.0750, 80.2790, 1),
                ("res-med-1", "medical_kits", "Trauma & Waterborne Med Kits (Demo)", 45, 0, "kits", "Central Medical Warehouse", 13.0885, 80.2640, 1),
                ("res-food-1", "food_supplies", "Ready-to-Eat Ration Packs (Demo)", 300, 0, "packs", "Civic Relief Hub", 13.0905, 80.2680, 1),
                ("res-shlt-1", "shelters", "Emergency Shelter Bed Capacity (Demo)", 250, 0, "beds", "North High School Relief Camp", 13.0920, 80.2610, 1),
            ]
            conn.executemany(
                """
                INSERT INTO emergency_resources
                (id, resource_type, name, total_available, allocated_proposed, unit, base_location, latitude, longitude, is_demo_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_resources,
            )
