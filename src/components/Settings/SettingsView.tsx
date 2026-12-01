import { useState, type FormEvent } from "react";
import type { RiskWeights, SystemInfo } from "../../types/api";
import { apiClient } from "../../services/apiClient";

interface SettingsViewProps {
  weights: RiskWeights;
  systemInfo: SystemInfo | null;
  onWeightsSaved: (weights: RiskWeights) => void;
  onError: (msg: string) => void;
}

export function SettingsView({
  weights,
  systemInfo,
  onWeightsSaved,
  onError,
}: SettingsViewProps) {
  const [draft, setDraft] = useState<RiskWeights>(weights);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSavedMsg("");
    onError("");
    const total =
      draft.people +
      draft.damage +
      draft.flood +
      draft.road_access +
      draft.facility_proximity;
    if (total <= 0) {
      onError("Sum of risk scoring weights must be greater than zero.");
      return;
    }

    try {
      setSaving(true);
      const updated = await apiClient.updateRiskWeights(draft);
      onWeightsSaved(updated);
      setSavedMsg("Risk scoring weights updated and applied to active session.");
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to save weights.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-label="System and Risk Engine Settings" className="space-y-6">
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <h2 className="text-base font-bold text-white">
          Configurable Risk Prioritisation Weights
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Adjust the relative importance of each disaster indicator. Weights are automatically
          normalized to 100% during risk calculation.
        </p>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {(
              [
                ["people", "Exposed People"],
                ["damage", "Building Damage"],
                ["flood", "Flood Severity"],
                ["road_access", "Road Disruption"],
                ["facility_proximity", "Facility Distance"],
              ] as Array<[keyof RiskWeights, string]>
            ).map(([key, label]) => (
              <div key={key}>
                <label
                  htmlFor={`weight-${key}`}
                  className="block text-xs font-semibold text-slate-300"
                >
                  {label}
                </label>
                <input
                  id={`weight-${key}`}
                  type="number"
                  step="0.05"
                  min={0}
                  max={1}
                  value={draft[key]}
                  onChange={(e) =>
                    setDraft((prev) => ({
                      ...prev,
                      [key]: Number(e.target.value),
                    }))
                  }
                  className="mt-1.5 w-full rounded-lg border border-navy-600 bg-navy-800 px-3 py-2 text-sm text-white"
                />
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-emergency-orange px-4 py-2 text-xs font-bold text-navy-950 hover:bg-amber-400 disabled:opacity-50"
            >
              {saving ? "Saving & Recalculating..." : "Save Risk Weights"}
            </button>
            {savedMsg && (
              <span role="status" className="text-xs font-semibold text-emerald-300">
                {savedMsg}
              </span>
            )}
          </div>
        </form>
      </div>

      {systemInfo && (
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h2 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-200">
            System Capabilities &amp; Sentinel-1/2 Integration Status
          </h2>
          <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
            <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-3">
              <dt className="text-slate-400">Computer Vision Model</dt>
              <dd className="mt-1 font-semibold text-white">
                {systemInfo.cv_model.model_name} ({systemInfo.cv_model.note})
              </dd>
            </div>
            <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-3">
              <dt className="text-slate-400">Upload Limits</dt>
              <dd className="mt-1 font-semibold text-white">
                Images: {systemInfo.limits.max_image_size_mb} MB • Videos:{" "}
                {systemInfo.limits.max_video_size_mb} MB • Batch:{" "}
                {systemInfo.limits.max_batch_files} files
              </dd>
            </div>
            <div className="rounded-lg border border-navy-700 bg-navy-800/50 p-3 sm:col-span-2">
              <dt className="text-slate-400">Sentinel-1 / Sentinel-2 Satellite Feed</dt>
              <dd className="mt-1 font-semibold text-yellow-200">
                {systemInfo.integrations.sentinel_1_2.note}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </section>
  );
}
