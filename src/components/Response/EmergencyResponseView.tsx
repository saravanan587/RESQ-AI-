import { useState } from "react";
import type { AnalysisSessionSummary, EmergencyResourceItem } from "../../types/api";
import { apiClient } from "../../services/apiClient";
import { AccessibleTable } from "../common/AccessibleTable";
import { RiskBadge } from "../Layout/StatusBadge";

interface EmergencyResponseViewProps {
  session: AnalysisSessionSummary | null;
  resources: EmergencyResourceItem[];
  onResourcesUpdated: (updated: EmergencyResourceItem[]) => void;
  onError: (msg: string) => void;
}

export function EmergencyResponseView({
  session,
  resources,
  onResourcesUpdated,
  onError,
}: EmergencyResponseViewProps) {
  const [savingId, setSavingId] = useState<string | null>(null);
  const [draftQty, setDraftQty] = useState<Record<string, number>>({});

  async function handleSaveResource(res: EmergencyResourceItem) {
    const qty = draftQty[res.id] ?? res.total_available;
    try {
      setSavingId(res.id);
      const updated = await apiClient.updateResource(res.id, qty);
      onResourcesUpdated(resources.map((r) => (r.id === res.id ? updated : r)));
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to update resource inventory.");
    } finally {
      setSavingId(null);
    }
  }

  const recommendations = session?.recommendations ?? [];

  return (
    <section aria-label="Emergency Response Planning" className="space-y-6">
      <div
        role="status"
        className="rounded-xl border border-orange-500/40 bg-orange-950/30 p-4 text-xs text-orange-200"
      >
        <strong>Decision-Support Boundary:</strong> All resource allocations listed below carry
        status <code>PROPOSED_NOT_DEPLOYED</code>. RESQ-AI recommends optimal staging based on
        risk and road accessibility; human commanders authorize actual dispatch.
      </div>

      <div className="space-y-3">
        <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200">
          Proposed Emergency Resource Allocations ({recommendations.length})
        </h2>
        <AccessibleTable
          caption="Proposed rescue resource allocation recommendations"
          rows={recommendations}
          rowKey={(r) => r.id}
          emptyMessage="Run an analysis to generate location-specific resource and route recommendations."
          columns={[
            { key: "zone", header: "Target Zone", render: (r) => r.zone_name },
            {
              key: "priority",
              header: "Priority",
              render: (r) => <RiskBadge category={r.priority} />,
            },
            {
              key: "res",
              header: "Resource & Qty",
              render: (r) => (
                <span className="font-semibold text-white">
                  {r.quantity}x {r.resource_type.replace("_", " ")}
                </span>
              ),
            },
            {
              key: "reason",
              header: "Justification",
              render: (r) => <span className="whitespace-normal">{r.reason}</span>,
            },
            {
              key: "route",
              header: "Suggested Route & Facilities",
              render: (r) => (
                <div className="whitespace-normal text-xs">
                  <p className="text-slate-200">{r.suggested_route}</p>
                  {r.nearest_hospital && (
                    <p className="text-emerald-300">Hospital: {r.nearest_hospital}</p>
                  )}
                  {r.nearest_shelter && (
                    <p className="text-cyan-300">Shelter: {r.nearest_shelter}</p>
                  )}
                </div>
              ),
            },
            {
              key: "status",
              header: "Deployment Status",
              render: (r) => (
                <span className="rounded border border-yellow-500/40 bg-yellow-950/40 px-2 py-0.5 text-[11px] font-semibold text-yellow-200">
                  {r.deployment_status}
                </span>
              ),
            },
          ]}
        />
      </div>

      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <h2 className="mb-1 text-sm font-bold uppercase tracking-wider text-slate-200">
          Configurable Demonstration Emergency Resource Inventory
        </h2>
        <p className="mb-4 text-xs text-slate-400">
          Adjust available demonstration squads, ambulances, boats, medical kits, food packs,
          and shelter beds. Future analyses constrain proposed allocations to these quantities.
        </p>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {resources.map((res) => (
            <div
              key={res.id}
              className="rounded-lg border border-navy-700 bg-navy-800/60 p-4"
            >
              <p className="text-sm font-bold text-white">{res.name}</p>
              <p className="text-xs text-slate-400">
                Base: {res.base_location} ({res.unit})
              </p>
              <div className="mt-3 flex items-center gap-2">
                <label htmlFor={`res-${res.id}`} className="sr-only">
                  Available quantity for {res.name}
                </label>
                <input
                  id={`res-${res.id}`}
                  type="number"
                  min={0}
                  max={10000}
                  value={draftQty[res.id] ?? res.total_available}
                  onChange={(e) =>
                    setDraftQty((prev) => ({
                      ...prev,
                      [res.id]: Number(e.target.value),
                    }))
                  }
                  className="w-24 rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-sm text-white"
                />
                <button
                  type="button"
                  disabled={savingId === res.id}
                  onClick={() => handleSaveResource(res)}
                  className="rounded-lg bg-navy-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-600 disabled:opacity-50"
                >
                  {savingId === res.id ? "Saving..." : "Update"}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
