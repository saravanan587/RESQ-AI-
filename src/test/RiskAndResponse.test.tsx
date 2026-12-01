import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SettingsView } from "../components/Settings/SettingsView";
import { EmergencyResponseView } from "../components/Response/EmergencyResponseView";
import type { AnalysisSessionSummary, EmergencyResourceItem } from "../types/api";

describe("Risk weights and Emergency Response decision-support boundaries", () => {
  it("validates non-zero sum for configurable risk weights", () => {
    const onError = vi.fn();
    render(
      <SettingsView
        weights={{
          people: 0,
          damage: 0,
          flood: 0,
          road_access: 0,
          facility_proximity: 0,
        }}
        systemInfo={null}
        onWeightsSaved={vi.fn()}
        onError={onError}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Save Risk Weights/i }));
    expect(onError).toHaveBeenCalledWith(
      expect.stringMatching(/greater than zero/i)
    );
  });

  it("clearly marks proposed allocations as PROPOSED_NOT_DEPLOYED", () => {
    const mockSession: AnalysisSessionSummary = {
      session_id: "s1",
      created_at: "2026-12-01T00:00:00Z",
      source_type: "drone_image",
      label: "Test",
      status: "completed",
      is_demo_data: true,
      processing_time_ms: 100,
      people_count: 2,
      vehicle_count: 1,
      building_count: 1,
      damaged_buildings: 1,
      flood_coverage_pct: 30,
      critical_zones: 1,
      original_file_url: null,
      annotated_file_url: null,
      after_file_url: null,
      detections: [],
      damage_assessment: null,
      geospatial_summary: null,
      risk_assessments: [],
      recommendations: [
        {
          id: "rec-1",
          session_id: "s1",
          zone_name: "North-West Sector",
          priority: "CRITICAL",
          resource_type: "rescue_teams",
          quantity: 2,
          reason: "Stranded persons",
          suggested_route: "Via Highland Relief Corridor",
          nearest_hospital: "Metro General",
          nearest_shelter: "North Civic High School",
          route_distance_km: 1.4,
          route_coordinates: [],
          deployment_status: "PROPOSED_NOT_DEPLOYED",
        },
      ],
      agent_logs: [],
      frame_detections: [],
      camera_metadata: null,
    };

    const resources: EmergencyResourceItem[] = [
      {
        id: "r1",
        resource_type: "rescue_teams",
        name: "Swift Water Squads",
        total_available: 6,
        allocated_proposed: 0,
        unit: "teams",
        base_location: "Central Depot",
        latitude: 13.08,
        longitude: 80.27,
        is_demo_data: true,
      },
    ];

    render(
      <EmergencyResponseView
        session={mockSession}
        resources={resources}
        onResourcesUpdated={vi.fn()}
        onError={vi.fn()}
      />
    );

    expect(screen.getAllByText(/PROPOSED_NOT_DEPLOYED/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/^Swift Water Squads$/i)).toBeInTheDocument();
  });
});
