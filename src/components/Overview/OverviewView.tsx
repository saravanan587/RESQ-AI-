import {
  AlertTriangle,
  Bot,
  Building2,
  Car,
  CheckCircle2,
  Clock,
  ShieldAlert,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AnalysisSessionSummary, NavSectionId } from "../../types/api";
import { MetricCard } from "../common/MetricCard";
import { AgentStatusBadge, RiskBadge } from "../Layout/StatusBadge";

interface OverviewViewProps {
  activeSession: AnalysisSessionSummary | null;
  sessions: AnalysisSessionSummary[];
  onNavigate: (section: NavSectionId) => void;
  onRunDemo: (scenario: "flood_pair" | "street_rescue") => void;
  isBusy: boolean;
}

export function OverviewView({
  activeSession,
  sessions,
  onNavigate,
  onRunDemo,
  isBusy,
}: OverviewViewProps) {
  if (!activeSession) {
    return (
      <section aria-label="Overview Empty State" className="space-y-6">
        <div className="rounded-2xl border border-navy-700 bg-navy-900 p-8 text-center">
          <h2 className="text-xl font-bold text-white">
            RESQ-AI Command Centre Ready
          </h2>
          <p className="mx-auto mt-2 max-w-2xl text-sm text-slate-300">
            No disaster media has been analyzed yet. Upload satellite imagery, UAV
            photos, before/after pairs, or drone video in Disaster Analysis — or run
            one of the clearly labeled demonstration scenarios below.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onRunDemo("flood_pair")}
              className="rounded-lg bg-emergency-orange px-4 py-2 text-sm font-semibold text-navy-950 hover:bg-amber-400 disabled:opacity-50"
            >
              Run Flood Before/After Demo
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onNavigate("analysis")}
              className="rounded-lg border border-navy-600 bg-navy-800 px-4 py-2 text-sm font-semibold text-white hover:bg-navy-700"
            >
              Upload Real Disaster Media
            </button>
          </div>
        </div>
      </section>
    );
  }

  const chartData = [
    { name: "People", count: activeSession.people_count },
    { name: "Vehicles", count: activeSession.vehicle_count },
    { name: "Buildings", count: activeSession.building_count },
    { name: "Damaged", count: activeSession.damaged_buildings },
    { name: "Critical Zones", count: activeSession.critical_zones },
  ];

  const affectedAreas = activeSession.risk_assessments.length;

  return (
    <section aria-label="Command Centre Overview" className="space-y-6">
      {activeSession.is_demo_data && (
        <div
          role="status"
          className="rounded-xl border border-yellow-500/40 bg-yellow-950/30 px-4 py-2.5 text-xs font-medium text-yellow-200"
        >
          DEMONSTRATION DATA ACTIVE: Current metrics come from clearly labeled sample
          imagery and simulated UAV telemetry. Upload real media in Disaster Analysis for live evaluation.
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard
          label="Detected People"
          value={activeSession.people_count}
          subtitle="YOLO person detections"
          accent="red"
          icon={<Users className="h-5 w-5 text-emergency-red" aria-hidden="true" />}
        />
        <MetricCard
          label="Detected Vehicles"
          value={activeSession.vehicle_count}
          subtitle="Cars, trucks, boats & transport"
          accent="orange"
          icon={<Car className="h-5 w-5 text-emergency-orange" aria-hidden="true" />}
        />
        <MetricCard
          label="Buildings Identified"
          value={activeSession.building_count}
          subtitle={`${activeSession.damaged_buildings} potentially flood-impacted`}
          accent="yellow"
          icon={<Building2 className="h-5 w-5 text-emergency-yellow" aria-hidden="true" />}
        />
        <MetricCard
          label="Flood Coverage"
          value={`${activeSession.flood_coverage_pct.toFixed(1)}%`}
          subtitle={activeSession.damage_assessment?.flood_severity ?? "Assessed"}
          accent="cyan"
          icon={<AlertTriangle className="h-5 w-5 text-emergency-cyan" aria-hidden="true" />}
        />
        <MetricCard
          label="Critical Risk Locations"
          value={activeSession.critical_zones}
          subtitle={`${affectedAreas} total sector(s) evaluated`}
          accent="red"
          icon={<ShieldAlert className="h-5 w-5 text-emergency-red" aria-hidden="true" />}
        />
        <MetricCard
          label="Processing Status"
          value={activeSession.status.toUpperCase()}
          subtitle={`${activeSession.processing_time_ms.toFixed(0)} ms pipeline runtime`}
          accent="green"
          icon={<CheckCircle2 className="h-5 w-5 text-emergency-green" aria-hidden="true" />}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200">
              Detection &amp; Impact Distribution
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("detection")}
              className="text-xs font-semibold text-emergency-yellow hover:underline"
            >
              Inspect Detections
            </button>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1a2d4f" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0b1426",
                    borderColor: "#263f6b",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="count" fill="#f97316" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-slate-200">
              <Bot className="h-4 w-4 text-emergency-orange" aria-hidden="true" />
              5-Agent Pipeline Status
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("agents")}
              className="text-xs font-semibold text-emergency-yellow hover:underline"
            >
              Open Agent Centre
            </button>
          </div>
          <ul className="space-y-2.5">
            {activeSession.agent_logs.map((log) => (
              <li
                key={log.id}
                className="flex items-center justify-between gap-3 rounded-lg border border-navy-700 bg-navy-800/60 px-3 py-2"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-white">
                    {log.agent_name}
                  </p>
                  <p className="truncate text-xs text-slate-400">{log.summary}</p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span className="text-[11px] text-slate-400">
                    {log.duration_ms.toFixed(0)} ms
                  </span>
                  <AgentStatusBadge status={log.status} />
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200">
              Top Prioritised Sectors
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("risk")}
              className="text-xs font-semibold text-emergency-yellow hover:underline"
            >
              Full Risk Matrix
            </button>
          </div>
          <div className="space-y-2.5">
            {activeSession.risk_assessments.slice(0, 4).map((risk) => (
              <div
                key={risk.id}
                className="flex items-center justify-between gap-3 rounded-lg border border-navy-700 bg-navy-800/50 p-3"
              >
                <div>
                  <p className="text-sm font-semibold text-white">{risk.zone_name}</p>
                  <p className="text-xs text-slate-400">{risk.recommended_action}</p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span className="text-sm font-bold text-slate-200">
                    {risk.risk_score.toFixed(1)}
                  </span>
                  <RiskBadge category={risk.risk_category} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-slate-200">
            <Clock className="h-4 w-4 text-emergency-cyan" aria-hidden="true" />
            Recent Analysis Activity
          </h2>
          <ul className="space-y-2">
            {sessions.slice(0, 5).map((s) => (
              <li
                key={s.session_id}
                className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-800/40 px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <p className="truncate font-semibold text-slate-100">{s.label}</p>
                  <p className="text-slate-400">
                    {s.source_type} • {new Date(s.created_at).toLocaleString()}
                  </p>
                </div>
                <span className="ml-2 shrink-0 rounded bg-navy-700 px-2 py-0.5 text-[11px] font-medium text-slate-200">
                  {s.people_count}P / {s.vehicle_count}V
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
