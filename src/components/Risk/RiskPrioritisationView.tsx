import type { AnalysisSessionSummary } from "../../types/api";
import { RiskBadge } from "../Layout/StatusBadge";

interface RiskPrioritisationViewProps {
  session: AnalysisSessionSummary | null;
}

export function RiskPrioritisationView({ session }: RiskPrioritisationViewProps) {
  const risks = session?.risk_assessments ?? [];

  if (!session || risks.length === 0) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
        No risk assessments calculated yet. Run an analysis to view prioritized emergency sectors.
      </div>
    );
  }

  return (
    <section aria-label="Risk Prioritisation Engine" className="space-y-6">
      <div
        role="note"
        className="rounded-xl border border-yellow-500/40 bg-yellow-950/30 p-4 text-xs text-yellow-200"
      >
        <strong>Methodology Disclaimer:</strong> {risks[0].disclaimer}
      </div>

      <div className="space-y-4">
        {risks.map((risk) => (
          <article
            key={risk.id}
            className="rounded-xl border border-navy-700 bg-navy-900 p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-white">{risk.zone_name}</h2>
                <p className="text-xs text-slate-400">
                  {risk.latitude !== null && risk.longitude !== null
                    ? `Coordinates: ${risk.latitude.toFixed(6)}, ${risk.longitude.toFixed(6)}`
                    : "Coordinates unavailable (missing UAV metadata)"}
                  {risk.facility_distance_km !== null
                    ? ` • Nearest Facility: ${risk.facility_distance_km.toFixed(2)} km`
                    : ""}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xl font-extrabold text-white">
                  {risk.risk_score.toFixed(1)}
                  <span className="text-xs font-normal text-slate-400">/100</span>
                </span>
                <RiskBadge category={risk.risk_category} />
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-2.5 text-xs">
                <span className="text-slate-400">Detected People</span>
                <p className="mt-0.5 text-sm font-bold text-white">{risk.people_count}</p>
              </div>
              <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-2.5 text-xs">
                <span className="text-slate-400">Damaged Buildings</span>
                <p className="mt-0.5 text-sm font-bold text-white">{risk.damaged_buildings}</p>
              </div>
              <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-2.5 text-xs">
                <span className="text-slate-400">Flood Sub-Score</span>
                <p className="mt-0.5 text-sm font-bold text-white">
                  {risk.flood_severity_score.toFixed(0)}/100
                </p>
              </div>
              <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-2.5 text-xs">
                <span className="text-slate-400">Road Penalty</span>
                <p className="mt-0.5 text-sm font-bold text-white">
                  {risk.road_access_penalty.toFixed(0)}/100
                </p>
              </div>
            </div>

            <div className="mt-4 space-y-1.5 text-xs text-slate-300">
              <p className="font-semibold text-emergency-yellow">
                Recommended Action: {risk.recommended_action}
              </p>
              <ul className="list-disc space-y-1 pl-5 text-slate-300">
                {risk.reasons.map((reason, idx) => (
                  <li key={idx}>{reason}</li>
                ))}
              </ul>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
