import type {
  AnalysisSessionSummary,
  EmergencyResourceItem,
  GeorefEvalPoint,
  GeorefEvalResponse,
  RiskWeights,
  SourceType,
  SystemInfo,
} from "../types/api";

const API_BASE = "/api";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // Ignore parse errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const apiClient = {
  async getSystemInfo(): Promise<SystemInfo> {
    const res = await fetch(`${API_BASE}/system/info`);
    return handleResponse<SystemInfo>(res);
  },

  async listSessions(): Promise<AnalysisSessionSummary[]> {
    const res = await fetch(`${API_BASE}/sessions`);
    return handleResponse<AnalysisSessionSummary[]>(res);
  },

  async getSessionDetail(sessionId: string): Promise<AnalysisSessionSummary> {
    const res = await fetch(`${API_BASE}/sessions/${encodeURIComponent(sessionId)}`);
    return handleResponse<AnalysisSessionSummary>(res);
  },

  async getLatestSession(): Promise<AnalysisSessionSummary | null> {
    const res = await fetch(`${API_BASE}/sessions/latest/detail`);
    return handleResponse<AnalysisSessionSummary | null>(res);
  },

  async runDemoAnalysis(
    scenario: "flood_pair" | "street_rescue" = "flood_pair"
  ): Promise<AnalysisSessionSummary> {
    const res = await fetch(`${API_BASE}/analyze/demo?scenario=${scenario}`, {
      method: "POST",
    });
    return handleResponse<AnalysisSessionSummary>(res);
  },

  async analyzeImage(params: {
    file: File;
    afterFile?: File | null;
    sourceType: SourceType;
    label?: string;
    latitude?: string;
    longitude?: string;
    altitudeM?: string;
    gimbalPitchDeg?: string;
    yawDeg?: string;
    hfovDeg?: string;
  }): Promise<AnalysisSessionSummary> {
    const form = new FormData();
    form.append("file", params.file);
    if (params.afterFile) {
      form.append("after_file", params.afterFile);
    }
    form.append("source_type", params.sourceType);
    if (params.label?.trim()) form.append("label", params.label.trim());
    if (params.latitude?.trim()) form.append("latitude", params.latitude.trim());
    if (params.longitude?.trim()) form.append("longitude", params.longitude.trim());
    if (params.altitudeM?.trim()) form.append("altitude_m", params.altitudeM.trim());
    if (params.gimbalPitchDeg?.trim()) form.append("gimbal_pitch_deg", params.gimbalPitchDeg.trim());
    if (params.yawDeg?.trim()) form.append("yaw_deg", params.yawDeg.trim());
    if (params.hfovDeg?.trim()) form.append("hfov_deg", params.hfovDeg.trim());

    const res = await fetch(`${API_BASE}/analyze/image`, {
      method: "POST",
      body: form,
    });
    return handleResponse<AnalysisSessionSummary>(res);
  },

  async analyzeVideo(params: {
    file: File;
    label?: string;
    latitude?: string;
    longitude?: string;
    altitudeM?: string;
  }): Promise<AnalysisSessionSummary> {
    const form = new FormData();
    form.append("file", params.file);
    if (params.label?.trim()) form.append("label", params.label.trim());
    if (params.latitude?.trim()) form.append("latitude", params.latitude.trim());
    if (params.longitude?.trim()) form.append("longitude", params.longitude.trim());
    if (params.altitudeM?.trim()) form.append("altitude_m", params.altitudeM.trim());

    const res = await fetch(`${API_BASE}/analyze/video`, {
      method: "POST",
      body: form,
    });
    return handleResponse<AnalysisSessionSummary>(res);
  },

  async analyzeBatch(files: File[], sourceType: SourceType): Promise<AnalysisSessionSummary[]> {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    form.append("source_type", sourceType);
    const res = await fetch(`${API_BASE}/analyze/batch`, {
      method: "POST",
      body: form,
    });
    return handleResponse<AnalysisSessionSummary[]>(res);
  },

  async getMapGeoJson(sessionId?: string): Promise<GeoJSON.FeatureCollection> {
    const q = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    const res = await fetch(`${API_BASE}/map/geojson${q}`);
    return handleResponse<GeoJSON.FeatureCollection>(res);
  },

  async getResources(): Promise<EmergencyResourceItem[]> {
    const res = await fetch(`${API_BASE}/resources`);
    return handleResponse<EmergencyResourceItem[]>(res);
  },

  async updateResource(resourceId: string, totalAvailable: number): Promise<EmergencyResourceItem> {
    const res = await fetch(`${API_BASE}/resources/${encodeURIComponent(resourceId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ total_available: totalAvailable }),
    });
    return handleResponse<EmergencyResourceItem>(res);
  },

  async getRiskWeights(): Promise<RiskWeights> {
    const res = await fetch(`${API_BASE}/settings/risk-weights`);
    return handleResponse<RiskWeights>(res);
  },

  async updateRiskWeights(weights: RiskWeights): Promise<RiskWeights> {
    const res = await fetch(`${API_BASE}/settings/risk-weights`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(weights),
    });
    return handleResponse<RiskWeights>(res);
  },

  async evaluateGeorefAccuracy(points: GeorefEvalPoint[]): Promise<GeorefEvalResponse> {
    const res = await fetch(`${API_BASE}/geospatial/evaluate-accuracy`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ points }),
    });
    return handleResponse<GeorefEvalResponse>(res);
  },

  async getSummaryReport(sessionId?: string): Promise<Record<string, unknown>> {
    const q = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    const res = await fetch(`${API_BASE}/reports/summary${q}`);
    return handleResponse<Record<string, unknown>>(res);
  },
};
