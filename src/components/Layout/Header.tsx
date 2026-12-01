import { Menu, Play, RefreshCw } from "lucide-react";
import type { AnalysisSessionSummary, SystemInfo } from "../../types/api";

interface HeaderProps {
  title: string;
  activeSession: AnalysisSessionSummary | null;
  sessions: AnalysisSessionSummary[];
  systemInfo: SystemInfo | null;
  isBusy: boolean;
  onSelectSession: (sessionId: string) => void;
  onRunDemo: (scenario: "flood_pair" | "street_rescue") => void;
  onRefresh: () => void;
  onToggleMobileMenu: () => void;
}

export function Header({
  title,
  activeSession,
  sessions,
  systemInfo,
  isBusy,
  onSelectSession,
  onRunDemo,
  onRefresh,
  onToggleMobileMenu,
}: HeaderProps) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-700 bg-navy-900/90 px-4 py-3 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-lg border border-navy-600 p-2 text-slate-200 hover:bg-navy-800 lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <div>
          <h1 className="text-lg font-bold tracking-tight text-white sm:text-xl">
            {title}
          </h1>
          <p className="text-xs text-slate-400">
            From Disaster Detection to Intelligent Rescue Planning
            {systemInfo?.cv_model?.loaded
              ? ` • Model: ${systemInfo.cv_model.model_name}`
              : systemInfo?.cv_model?.fallback_active
              ? " • CV: OpenCV Fallback"
              : ""}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {sessions.length > 0 && (
          <div className="flex items-center gap-2">
            <label htmlFor="session-selector" className="sr-only">
              Active analysis session
            </label>
            <select
              id="session-selector"
              value={activeSession?.session_id ?? ""}
              onChange={(e) => onSelectSession(e.target.value)}
              className="max-w-[230px] rounded-lg border border-navy-600 bg-navy-800 px-3 py-1.5 text-xs font-medium text-slate-100"
            >
              {sessions.map((s) => (
                <option key={s.session_id} value={s.session_id}>
                  {s.is_demo_data ? "[DEMO] " : ""}
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        )}

        <button
          type="button"
          disabled={isBusy}
          onClick={() => onRunDemo("flood_pair")}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emergency-orange px-3 py-1.5 text-xs font-semibold text-navy-950 transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          Run Flood Demo
        </button>

        <button
          type="button"
          disabled={isBusy}
          onClick={() => onRunDemo("street_rescue")}
          className="inline-flex items-center gap-1.5 rounded-lg border border-navy-600 bg-navy-800 px-3 py-1.5 text-xs font-semibold text-slate-100 transition hover:bg-navy-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Play className="h-3.5 w-3.5 text-emergency-yellow" aria-hidden="true" />
          Street Demo
        </button>

        <button
          type="button"
          disabled={isBusy}
          onClick={onRefresh}
          aria-label="Refresh telemetry and sessions"
          className="rounded-lg border border-navy-600 bg-navy-800 p-1.5 text-slate-300 hover:bg-navy-700 hover:text-white disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${isBusy ? "animate-spin" : ""}`} aria-hidden="true" />
        </button>
      </div>
    </header>
  );
}
