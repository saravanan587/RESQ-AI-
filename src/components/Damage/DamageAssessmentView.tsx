import type { AnalysisSessionSummary } from "../../types/api";
import { MetricCard } from "../common/MetricCard";

interface DamageAssessmentViewProps {
  session: AnalysisSessionSummary | null;
}

export function DamageAssessmentView({ session }: DamageAssessmentViewProps) {
  const da = session?.damage_assessment;
  if (!session || !da) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
        No damage assessment available yet. Run an analysis to evaluate flood coverage and building impact.
      </div>
    );
  }

  return (
    <section aria-label="Damage Assessment" className="space-y-6">
      <div
        role="note"
        className="rounded-xl border border-cyan-500/40 bg-cyan-950/30 p-4 text-xs text-cyan-200"
      >
        <strong>Model vs Heuristic Transparency:</strong> {da.model_vs_heuristic_note}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Flood Coverage"
          value={`${da.flood_coverage_pct.toFixed(1)}%`}
          subtitle={`Severity: ${da.flood_severity}`}
          accent="cyan"
        />
        <MetricCard
          label="Impacted Buildings"
          value={`${da.potentially_damaged_buildings} / ${da.total_buildings_observed}`}
          subtitle="Flood-exposed structural footprints"
          accent="orange"
        />
        <MetricCard
          label="Disrupted Roads"
          value={da.blocked_roads_count}
          subtitle="Blocked or partially flooded corridors"
          accent="red"
        />
        <MetricCard
          label="Damage Severity Index"
          value={`${da.damage_severity_score.toFixed(1)} / 100`}
          subtitle={
            da.before_after_change_pct !== null
              ? `Before/After Change: ${da.before_after_change_pct.toFixed(1)}%`
              : "Single-timestamp evaluation"
          }
          accent="yellow"
        />
      </div>

      {session.after_file_url && session.original_file_url && (
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h2 className="mb-4 text-sm font-bold uppercase tracking-wider text-slate-200">
            Before-and-After Temporal Comparison
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <p className="mb-2 text-xs font-semibold text-slate-400">
                Pre-Disaster Baseline
              </p>
              <img
                src={session.original_file_url}
                alt="Pre-disaster baseline"
                className="max-h-80 w-full rounded-lg border border-navy-700 object-contain bg-navy-950"
              />
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold text-slate-400">
                Post-Disaster Scene
              </p>
              <img
                src={session.after_file_url}
                alt="Post-disaster scene"
                className="max-h-80 w-full rounded-lg border border-navy-700 object-contain bg-navy-950"
              />
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-200">
            Explainable Damage Findings
          </h3>
          <ul className="space-y-2 text-sm text-slate-300">
            {da.explanations.map((item, i) => (
              <li
                key={i}
                className="rounded-lg border border-navy-700 bg-navy-800/50 px-3 py-2"
              >
                {item}
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-200">
            Blocked / Flooded Road Segments
          </h3>
          {da.blocked_road_names.length === 0 ? (
            <p className="text-sm text-emerald-300">
              All monitored arterial road corridors remain passable.
            </p>
          ) : (
            <ul className="space-y-2 text-sm text-red-200">
              {da.blocked_road_names.map((road) => (
                <li
                  key={road}
                  className="rounded-lg border border-red-500/40 bg-red-950/30 px-3 py-2"
                >
                  {road}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
