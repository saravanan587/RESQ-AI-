import type { AnalysisSessionSummary } from "../../types/api";
import { AgentStatusBadge } from "../Layout/StatusBadge";

interface AgentCentreViewProps {
  session: AnalysisSessionSummary | null;
}

export function AgentCentreView({ session }: AgentCentreViewProps) {
  const logs = session?.agent_logs ?? [];

  return (
    <section aria-label="AI Agent Orchestration Centre" className="space-y-6">
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <h2 className="text-base font-bold text-white">
          LangGraph 5-Agent Orchestration Pipeline
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Each specialized agent executes real backend computation with typed inputs,
          deterministic decision logs, timing telemetry, and error handling.
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs font-semibold text-slate-300">
          {[
            "1. Image Detection",
            "2. Damage Assessment",
            "3. Geospatial Intelligence",
            "4. Risk Prioritisation",
            "5. Emergency Response",
          ].map((step, idx) => (
            <div key={step} className="flex items-center gap-2">
              <span className="rounded-lg border border-navy-600 bg-navy-800 px-3 py-1.5 text-slate-100">
                {step}
              </span>
              {idx < 4 && <span aria-hidden="true" className="text-emergency-orange">&rarr;</span>}
            </div>
          ))}
        </div>
      </div>

      {logs.length === 0 ? (
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
          No agent execution logs recorded yet. Run an analysis to inspect step-by-step agent reasoning.
        </div>
      ) : (
        <div className="space-y-4">
          {logs.map((log) => (
            <article
              key={log.id}
              className="rounded-xl border border-navy-700 bg-navy-900 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-white">{log.agent_name}</h3>
                  <p className="text-xs text-slate-400">{log.summary}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs text-slate-400">
                    {log.duration_ms.toFixed(1)} ms
                  </span>
                  <AgentStatusBadge status={log.status} />
                </div>
              </div>
              {log.decisions.length > 0 && (
                <ul className="mt-3 space-y-1.5 border-t border-navy-800 pt-3 text-xs text-slate-300">
                  {log.decisions.map((dec, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span className="text-emergency-yellow">&bull;</span>
                      <span>{dec}</span>
                    </li>
                  ))}
                </ul>
              )}
              {log.error_message && (
                <p className="mt-3 rounded bg-red-950/50 p-2 text-xs text-red-300">
                  Error: {log.error_message}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
