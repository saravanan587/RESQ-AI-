import type { RiskCategory } from "../../types/api";

export function RiskBadge({ category }: { category: RiskCategory | string }) {
  const styles: Record<string, string> = {
    CRITICAL: "bg-red-500/20 text-red-300 border-red-500/50",
    HIGH: "bg-orange-500/20 text-orange-300 border-orange-500/50",
    MEDIUM: "bg-yellow-500/20 text-yellow-200 border-yellow-500/50",
    LOW: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  };
  const cls = styles[category] ?? "bg-slate-700 text-slate-200 border-slate-500";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-bold tracking-wide ${cls}`}
    >
      {category}
    </span>
  );
}

export function AgentStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    completed: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
    warning: "bg-yellow-500/20 text-yellow-200 border-yellow-500/40",
    running: "bg-cyan-500/20 text-cyan-300 border-cyan-500/40",
    failed: "bg-red-500/20 text-red-300 border-red-500/40",
    idle: "bg-slate-700/60 text-slate-300 border-slate-600",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold uppercase ${
        styles[status] ?? styles.idle
      }`}
    >
      {status}
    </span>
  );
}
