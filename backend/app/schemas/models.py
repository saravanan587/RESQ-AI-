"""Pydantic data contracts and enums across RESQ-AI backend modules."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class RiskCategory(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class GeoreferenceStatus(str, Enum):
    PRECISE_METADATA = "precise_metadata"
    ESTIMATED_SENSOR = "estimated_sensor"
    UNAVAILABLE = "georeferencing_unavailable"


class AgentStatusEnum(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    WARNING = "warning"
    FAILED = "failed"


class SourceType(str, Enum):
    DRONE_IMAGE = "drone_image"
    SATELLITE_IMAGE = "satellite_image"
    DRONE_VIDEO = "drone_video"
    BEFORE_AFTER_PAIR = "before_after_pair"


class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float


class CameraMetadata(BaseModel):
    """UAV / satellite GPS and camera intrinsic/extrinsic parameters."""

    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    altitude_m: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    gimbal_pitch_deg: Optional[float] = Field(default=-90.0, ge=-90.0, le=90.0)
    yaw_deg: Optional[float] = Field(default=0.0, ge=-360.0, le=360.0)
    roll_deg: Optional[float] = Field(default=0.0, ge=-180.0, le=180.0)
    focal_length_mm: Optional[float] = Field(default=None, gt=0.0, le=2000.0)
    sensor_width_mm: Optional[float] = Field(default=None, gt=0.0, le=100.0)
    sensor_height_mm: Optional[float] = Field(default=None, gt=0.0, le=100.0)
    hfov_deg: Optional[float] = Field(default=None, gt=1.0, le=170.0)
    gsd_m_per_px: Optional[float] = Field(default=None, gt=0.0, le=100.0)
    image_width_px: Optional[int] = Field(default=None, gt=0)
    image_height_px: Optional[int] = Field(default=None, gt=0)
    source: str = "none"
    is_simulated: bool = False


class DetectionRecord(BaseModel):
    id: str
    session_id: str
    file_id: str
    object_class: str
    raw_label: str
    confidence: float = Field(ge=0.0, le=1.0)
    bbox: BoundingBox
    frame_index: Optional[int] = None
    video_timestamp_sec: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    georef_status: GeoreferenceStatus = GeoreferenceStatus.UNAVAILABLE
    georef_note: str = "Missing UAV GPS/camera metadata"
    timestamp: str
    source_file: str
    model_source: str = "yolov8n"


class DamageAssessmentResult(BaseModel):
    session_id: str
    flood_coverage_pct: float = Field(ge=0.0, le=100.0)
    flood_severity: str
    potentially_damaged_buildings: int = Field(ge=0)
    total_buildings_observed: int = Field(ge=0)
    blocked_roads_count: int = Field(ge=0)
    blocked_road_names: List[str] = Field(default_factory=list)
    before_after_change_pct: Optional[float] = None
    damage_severity_score: float = Field(ge=0.0, le=100.0)
    model_vs_heuristic_note: str
    explanations: List[str] = Field(default_factory=list)
    is_simulated_baseline: bool = False


class FacilityProximity(BaseModel):
    facility_id: str
    name: str
    facility_type: str
    latitude: float
    longitude: float
    distance_km: float
    capacity: Optional[int] = None
    status: str = "operational"


class GeospatialSummary(BaseModel):
    session_id: str
    georeferenced_count: int
    ungeoreferenced_count: int
    georef_status: GeoreferenceStatus
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    nearby_facilities: List[FacilityProximity] = Field(default_factory=list)
    affected_road_segments: List[Dict[str, Any]] = Field(default_factory=list)
    metadata_used: Optional[CameraMetadata] = None
    explanation: str


class RiskWeights(BaseModel):
    people: float = Field(default=0.30, ge=0.0, le=1.0)
    damage: float = Field(default=0.25, ge=0.0, le=1.0)
    flood: float = Field(default=0.20, ge=0.0, le=1.0)
    road_access: float = Field(default=0.15, ge=0.0, le=1.0)
    facility_proximity: float = Field(default=0.10, ge=0.0, le=1.0)

    @field_validator("facility_proximity")
    @classmethod
    def check_positive_sum(cls, v: float, info: Any) -> float:
        total = v + sum(
            info.data.get(k, 0.0)
            for k in ("people", "damage", "flood", "road_access")
        )
        if total <= 0.0:
            raise ValueError("Sum of risk weights must be greater than zero.")
        return v


class RiskAssessmentRecord(BaseModel):
    id: str
    session_id: str
    zone_name: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    risk_score: float = Field(ge=0.0, le=100.0)
    risk_category: RiskCategory
    people_count: int
    damaged_buildings: int
    flood_severity_score: float
    road_access_penalty: float
    facility_distance_km: Optional[float] = None
    reasons: List[str]
    recommended_action: str
    disclaimer: str = (
        "Heuristic decision-support score computed from configurable weights; "
        "not a scientifically validated casualty forecast."
    )


class EmergencyResourceItem(BaseModel):
    id: str
    resource_type: str
    name: str
    total_available: int = Field(ge=0)
    allocated_proposed: int = Field(default=0, ge=0)
    unit: str = "units"
    base_location: str
    latitude: float
    longitude: float
    is_demo_data: bool = True


class ResourceUpdateRequest(BaseModel):
    total_available: int = Field(ge=0, le=10000)


class ResponseRecommendation(BaseModel):
    id: str
    session_id: str
    zone_name: str
    priority: RiskCategory
    resource_type: str
    quantity: int = Field(ge=1)
    reason: str
    suggested_route: str
    nearest_hospital: Optional[str] = None
    nearest_shelter: Optional[str] = None
    route_distance_km: Optional[float] = None
    route_coordinates: List[List[float]] = Field(default_factory=list)
    deployment_status: str = "PROPOSED_NOT_DEPLOYED"


class AgentExecutionLog(BaseModel):
    id: str
    session_id: str
    agent_name: str
    status: AgentStatusEnum
    started_at: str
    finished_at: str
    duration_ms: float
    summary: str
    decisions: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None


class GeorefEvalPoint(BaseModel):
    label: str = "point"
    estimated_lat: float = Field(ge=-90.0, le=90.0)
    estimated_lon: float = Field(ge=-180.0, le=180.0)
    ground_truth_lat: float = Field(ge=-90.0, le=90.0)
    ground_truth_lon: float = Field(ge=-180.0, le=180.0)
    measurement_type: str = Field(
        default="actual_measured",
        pattern="^(actual_measured|simulated_test|unverified_estimate)$",
    )


class GeorefEvalRequest(BaseModel):
    points: List[GeorefEvalPoint] = Field(min_length=1, max_length=500)


class GeorefEvalResponse(BaseModel):
    sample_count: int
    mean_error_m: float
    max_error_m: float
    min_error_m: float
    within_10m_target_count: int
    meets_10m_target: bool
    measurement_type_breakdown: Dict[str, int]
    per_point_errors_m: List[Dict[str, Any]]
    verification_note: str


class AnalysisSessionSummary(BaseModel):
    session_id: str
    created_at: str
    source_type: SourceType
    label: str
    status: str
    is_demo_data: bool = False
    processing_time_ms: float
    people_count: int
    vehicle_count: int
    building_count: int
    damaged_buildings: int
    flood_coverage_pct: float
    critical_zones: int
    original_file_url: Optional[str] = None
    annotated_file_url: Optional[str] = None
    after_file_url: Optional[str] = None
    detections: List[DetectionRecord] = Field(default_factory=list)
    damage_assessment: Optional[DamageAssessmentResult] = None
    geospatial_summary: Optional[GeospatialSummary] = None
    risk_assessments: List[RiskAssessmentRecord] = Field(default_factory=list)
    recommendations: List[ResponseRecommendation] = Field(default_factory=list)
    agent_logs: List[AgentExecutionLog] = Field(default_factory=list)
    frame_detections: List[Dict[str, Any]] = Field(default_factory=list)
    camera_metadata: Optional[CameraMetadata] = None
