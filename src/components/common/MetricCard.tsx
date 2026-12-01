import type { ReactNode } from "react";

interface MetricCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  accent?: "default" | "red" | "orange" | "yellow" | "cyan" | "green";
  icon?: ReactNode;
}

const ACCENT_CLASSES = {
  default: "border-navy-700 bg-navy-900",
  red: "border-red-500/40 bg-navy-900",
  orange: "border-orange-500/40 bg-navy-900",
  yellow: "border-yellow-500/40 bg-navy-900",
  cyan: "border-cyan-500/40 bg-navy-900",
  green: "border-emerald-500/40 bg-navy-900",
};

export function MetricCard({
  label,
  value,
  subtitle,
  accent = "default",
  icon,
}: MetricCardProps) {
  return (
    <article
      className={`rounded-xl border p-4 shadow-sm transition hover:border-navy-600 ${ACCENT_CLASSES[accent]}`}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          {label}
        </p>
        {icon && <span className="text-slate-300">{icon}</span>}
      </div>
      <p className="mt-2 text-2xl font-bold tracking-tight text-white">{value}</p>
      {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
    </article>
  );
}
