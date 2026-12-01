export type RiskCategory = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export type GeoreferenceStatus =
  | "precise_metadata"
  | "estimated_sensor"
  | "georeferencing_unavailable";

export type AgentStatusEnum = "idle" | "running" | "completed" | "warning" | "failed";

export type SourceType =
  | "drone_image"
  | "satellite_image"
  | "drone_video"
  | "before_after_pair";

export interface BoundingBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface CameraMetadata {
  latitude: number | null;
  longitude: number | null;
  altitude_m: number | null;
  gimbal_pitch_deg: number | null;
  yaw_deg: number | null;
  roll_deg: number | null;
  focal_length_mm: number | null;
  sensor_width_mm: number | null;
  sensor_height_mm: number | null;
  hfov_deg: number | null;
  gsd_m_per_px: number | null;
  image_width_px: number | null;
  image_height_px: number | null;
  source: string;
  is_simulated: boolean;
}

export interface DetectionRecord {
  id: string;
  session_id: string;
  file_id: string;
  object_class: string;
  raw_label: string;
  confidence: number;
  bbox: BoundingBox;
  frame_index: number | null;
  video_timestamp_sec: number | null;
  latitude: number | null;
  longitude: number | null;
  georef_status: GeoreferenceStatus;
  georef_note: string;
  timestamp: string;
  source_file: string;
  model_source: string;
}

export interface DamageAssessmentResult {
  session_id: string;
  flood_coverage_pct: number;
  flood_severity: string;
  potentially_damaged_buildings: number;
  total_buildings_observed: number;
  blocked_roads_count: number;
  blocked_road_names: string[];
  before_after_change_pct: number | null;
  damage_severity_score: number;
  model_vs_heuristic_note: string;
  explanations: string[];
  is_simulated_baseline: boolean;
}

export interface FacilityProximity {
  facility_id: string;
  name: string;
  facility_type: string;
  latitude: number;
  longitude: number;
  distance_km: number;
  capacity: number | null;
  status: string;
}

export interface GeospatialSummary {
  session_id: string;
  georeferenced_count: number;
  ungeoreferenced_count: number;
  georef_status: GeoreferenceStatus;
  center_lat: number | null;
  center_lon: number | null;
  nearby_facilities: FacilityProximity[];
  affected_road_segments: Array<{
    road_id: string;
    name: string;
    highway: string;
    access_status: string;
    coordinates: number[][];
  }>;
  metadata_used: CameraMetadata | null;
  explanation: string;
}

export interface RiskAssessmentRecord {
  id: string;
  session_id: string;
  zone_name: string;
  latitude: number | null;
  longitude: number | null;
  risk_score: number;
  risk_category: RiskCategory;
  people_count: number;
  damaged_buildings: number;
  flood_severity_score: number;
  road_access_penalty: number;
  facility_distance_km: number | null;
  reasons: string[];
  recommended_action: string;
  disclaimer: string;
}

export interface ResponseRecommendation {
  id: string;
  session_id: string;
  zone_name: string;
  priority: RiskCategory;
  resource_type: string;
  quantity: number;
  reason: string;
  suggested_route: string;
  nearest_hospital: string | null;
  nearest_shelter: string | null;
  route_distance_km: number | null;
  route_coordinates: number[][];
  deployment_status: string;
}

export interface AgentExecutionLog {
  id: string;
  session_id: string;
  agent_name: string;
  status: AgentStatusEnum;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  summary: string;
  decisions: string[];
  error_message: string | null;
}

export interface FrameDetectionSummary {
  frame_index: number;
  timestamp_sec: number;
  total_detections: number;
  counts: Record<string, number>;
}

export interface AnalysisSessionSummary {
  session_id: string;
  created_at: string;
  source_type: SourceType;
  label: string;
  status: string;
  is_demo_data: boolean;
  processing_time_ms: number;
  people_count: number;
  vehicle_count: number;
  building_count: number;
  damaged_buildings: number;
  flood_coverage_pct: number;
  critical_zones: number;
  original_file_url: string | null;
  annotated_file_url: string | null;
  after_file_url: string | null;
  detections: DetectionRecord[];
  damage_assessment: DamageAssessmentResult | null;
  geospatial_summary: GeospatialSummary | null;
  risk_assessments: RiskAssessmentRecord[];
  recommendations: ResponseRecommendation[];
  agent_logs: AgentExecutionLog[];
  frame_detections: FrameDetectionSummary[];
  camera_metadata: CameraMetadata | null;
}

export interface EmergencyResourceItem {
  id: string;
  resource_type: string;
  name: string;
  total_available: number;
  allocated_proposed: number;
  unit: string;
  base_location: string;
  latitude: number;
  longitude: number;
  is_demo_data: boolean;
}

export interface RiskWeights {
  people: number;
  damage: number;
  flood: number;
  road_access: number;
  facility_proximity: number;
}

export interface SystemInfo {
  app_name: string;
  version: string;
  environment: string;
  limits: {
    max_image_size_mb: number;
    max_video_size_mb: number;
    max_batch_files: number;
    video_frame_sample_fps: number;
    max_image_dimension: number;
  };
  cv_model: {
    model_name: string;
    loaded: boolean;
    initialized: boolean;
    fallback_active: boolean;
    note: string;
  };
  integrations: {
    sentinel_1_2: {
      configured: boolean;
      mode: string;
      note: string;
    };
  };
  recent_session_count: number;
}

export interface GeorefEvalPoint {
  label: string;
  estimated_lat: number;
  estimated_lon: number;
  ground_truth_lat: number;
  ground_truth_lon: number;
  measurement_type: "actual_measured" | "simulated_test" | "unverified_estimate";
}

export interface GeorefEvalResponse {
  sample_count: number;
  mean_error_m: number;
  max_error_m: number;
  min_error_m: number;
  within_10m_target_count: number;
  meets_10m_target: boolean;
  measurement_type_breakdown: Record<string, number>;
  per_point_errors_m: Array<{
    label: string;
    error_m: number;
    within_10m: boolean;
    measurement_type: string;
  }>;
  verification_note: string;
}

export type NavSectionId =
  | "overview"
  | "analysis"
  | "detection"
  | "damage"
  | "geospatial"
  | "agents"
  | "risk"
  | "response"
  | "reports"
  | "settings";
