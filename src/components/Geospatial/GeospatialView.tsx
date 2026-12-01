import { useState, type FormEvent } from "react";
import type { AnalysisSessionSummary, GeorefEvalResponse } from "../../types/api";
import { apiClient } from "../../services/apiClient";
import { DisasterMap } from "./DisasterMap";

interface GeospatialViewProps {
  session: AnalysisSessionSummary | null;
  geojson: GeoJSON.FeatureCollection | null;
}

export function GeospatialView({ session, geojson }: GeospatialViewProps) {
  const geo = session?.geospatial_summary;
  const [evalResult, setEvalResult] = useState<GeorefEvalResponse | null>(null);
  const [evalError, setEvalError] = useState("");
  const [estLat, setEstLat] = useState("13.07852");
  const [estLon, setEstLon] = useState("80.26854");
  const [gtLat, setGtLat] = useState("13.07850");
  const [gtLon, setGtLon] = useState("80.26850");
  const [measType, setMeasType] = useState<
    "actual_measured" | "simulated_test" | "unverified_estimate"
  >("simulated_test");

  async function handleEvalSubmit(e: FormEvent) {
    e.preventDefault();
    setEvalError("");
    try {
      const res = await apiClient.evaluateGeorefAccuracy([
        {
          label: "Verification Sample 1",
          estimated_lat: parseFloat(estLat),
          estimated_lon: parseFloat(estLon),
          ground_truth_lat: parseFloat(gtLat),
          ground_truth_lon: parseFloat(gtLon),
          measurement_type: measType,
        },
      ]);
      setEvalResult(res);
    } catch (err) {
      setEvalError(err instanceof Error ? err.message : "Evaluation failed.");
    }
  }

  return (
    <section aria-label="Geospatial Intelligence" className="space-y-6">
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-white">
              Interactive Geospatial Command Map
            </h2>
            <p className="text-xs text-slate-400">
              {geo ? geo.explanation : "Run an analysis to populate georeferenced detections and routing overlays."}
            </p>
          </div>
          {geo && (
            <span className="rounded-full border border-navy-600 bg-navy-800 px-3 py-1 text-xs font-semibold text-slate-200">
              Georeferenced: {geo.georeferenced_count} | Unavailable: {geo.ungeoreferenced_count}
            </span>
          )}
        </div>
        <DisasterMap geojson={geojson} session={session} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-200">
            Nearby Critical Facilities
          </h3>
          {!geo || geo.nearby_facilities.length === 0 ? (
            <p className="text-sm text-slate-400">
              No facility proximity data available (missing georeferencing coordinates).
            </p>
          ) : (
            <ul className="space-y-2 text-sm">
              {geo.nearby_facilities.map((fac) => (
                <li
                  key={fac.facility_id}
                  className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-800/50 px-3 py-2"
                >
                  <div>
                    <p className="font-semibold text-white">{fac.name}</p>
                    <p className="text-xs text-slate-400">
                      {fac.facility_type.toUpperCase()} • {fac.latitude.toFixed(4)},{" "}
                      {fac.longitude.toFixed(4)}
                    </p>
                  </div>
                  <span className="rounded bg-navy-700 px-2 py-1 text-xs font-bold text-emergency-cyan">
                    {fac.distance_km.toFixed(2)} km
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h3 className="mb-2 text-sm font-bold uppercase tracking-wider text-slate-200">
            Georeferencing Positional Accuracy Evaluator (Target &le; 10m)
          </h3>
          <p className="mb-4 text-xs text-slate-400">
            Compare estimated WGS84 detections against ground-truth survey points using
            WGS84 geodesic error. Simulated test errors are clearly separated from actual measured field data.
          </p>
          <form onSubmit={handleEvalSubmit} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="est-lat" className="block text-[11px] text-slate-400">
                  Estimated Lat
                </label>
                <input
                  id="est-lat"
                  type="number"
                  step="any"
                  value={estLat}
                  onChange={(e) => setEstLat(e.target.value)}
                  className="mt-1 w-full rounded border border-navy-600 bg-navy-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div>
                <label htmlFor="est-lon" className="block text-[11px] text-slate-400">
                  Estimated Lon
                </label>
                <input
                  id="est-lon"
                  type="number"
                  step="any"
                  value={estLon}
                  onChange={(e) => setEstLon(e.target.value)}
                  className="mt-1 w-full rounded border border-navy-600 bg-navy-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div>
                <label htmlFor="gt-lat" className="block text-[11px] text-slate-400">
                  Ground Truth Lat
                </label>
                <input
                  id="gt-lat"
                  type="number"
                  step="any"
                  value={gtLat}
                  onChange={(e) => setGtLat(e.target.value)}
                  className="mt-1 w-full rounded border border-navy-600 bg-navy-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div>
                <label htmlFor="gt-lon" className="block text-[11px] text-slate-400">
                  Ground Truth Lon
                </label>
                <input
                  id="gt-lon"
                  type="number"
                  step="any"
                  value={gtLon}
                  onChange={(e) => setGtLon(e.target.value)}
                  className="mt-1 w-full rounded border border-navy-600 bg-navy-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
            </div>
            <div>
              <label htmlFor="meas-type" className="block text-[11px] text-slate-400">
                Verification Data Classification
              </label>
              <select
                id="meas-type"
                value={measType}
                onChange={(e) => setMeasType(e.target.value as typeof measType)}
                className="mt-1 w-full rounded border border-navy-600 bg-navy-800 px-2.5 py-1.5 text-xs text-white"
              >
                <option value="simulated_test">Simulated Test Error</option>
                <option value="actual_measured">Actual Measured Ground Truth</option>
                <option value="unverified_estimate">Unverified Estimate</option>
              </select>
            </div>
            <button
              type="submit"
              className="rounded-lg bg-emergency-orange px-4 py-2 text-xs font-bold text-navy-950 hover:bg-amber-400"
            >
              Calculate Geodesic Error
            </button>
          </form>

          {evalError && <p className="mt-2 text-xs text-red-400">{evalError}</p>}
          {evalResult && (
            <div className="mt-4 rounded-lg border border-navy-600 bg-navy-800/70 p-3 text-xs text-slate-200">
              <p>
                <strong>Mean Error:</strong> {evalResult.mean_error_m.toFixed(2)} m |{" "}
                <strong>Samples:</strong> {evalResult.sample_count}
              </p>
              <p className="mt-1 text-slate-300">{evalResult.verification_note}</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
