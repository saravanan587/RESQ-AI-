import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

function mockFetchResponse(data: unknown, ok = true, status = 200) {
  return Promise.resolve({
    ok,
    status,
    json: () => Promise.resolve(data),
  } as Response);
}

describe("App integration and API error handling", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders command centre overview and handles empty state cleanly", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/system/info")) {
        return mockFetchResponse({
          app_name: "RESQ-AI",
          version: "1.0.0",
          environment: "test",
          limits: {
            max_image_size_mb: 20,
            max_video_size_mb: 100,
            max_batch_files: 10,
            video_frame_sample_fps: 2,
            max_image_dimension: 1280,
          },
          cv_model: {
            model_name: "yolov8n.pt",
            loaded: true,
            initialized: true,
            fallback_active: false,
            note: "Ready",
          },
          integrations: {
            sentinel_1_2: { configured: false, mode: "local", note: "Local mode" },
          },
          recent_session_count: 0,
        });
      }
      if (u.includes("/sessions/latest")) return mockFetchResponse(null);
      if (u.includes("/sessions")) return mockFetchResponse([]);
      if (u.includes("/resources")) return mockFetchResponse([]);
      if (u.includes("/risk-weights")) {
        return mockFetchResponse({
          people: 0.3,
          damage: 0.25,
          flood: 0.2,
          road_access: 0.15,
          facility_proximity: 0.1,
        });
      }
      return mockFetchResponse({});
    });

    render(<App />);
    await waitFor(() =>
      expect(screen.getByText(/RESQ-AI Command Centre Ready/i)).toBeInTheDocument()
    );
  });

  it("displays accessible error banner when backend API fails", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      mockFetchResponse({ detail: "Backend database offline" }, false, 500)
    );

    render(<App />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/Backend database offline/i);
  });
});
