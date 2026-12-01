import { useState, type FormEvent } from "react";
import { Film, ImagePlus, Layers, Upload } from "lucide-react";
import type { AnalysisSessionSummary, SourceType } from "../../types/api";
import { apiClient } from "../../services/apiClient";

interface DisasterAnalysisViewProps {
  onAnalysisComplete: (session: AnalysisSessionSummary) => void;
  onError: (msg: string) => void;
}

export function DisasterAnalysisView({
  onAnalysisComplete,
  onError,
}: DisasterAnalysisViewProps) {
  const [mode, setMode] = useState<"single" | "before_after" | "video" | "batch">("single");
  const [sourceType, setSourceType] = useState<SourceType>("drone_image");
  const [label, setLabel] = useState("");
  const [primaryFile, setPrimaryFile] = useState<File | null>(null);
  const [afterFile, setAfterFile] = useState<File | null>(null);
  const [batchFiles, setBatchFiles] = useState<File[]>([]);
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [altitudeM, setAltitudeM] = useState("");
  const [gimbalPitchDeg, setGimbalPitchDeg] = useState("-90");
  const [yawDeg, setYawDeg] = useState("0");
  const [hfovDeg, setHfovDeg] = useState("78");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onError("");

    try {
      setSubmitting(true);
      if (mode === "batch") {
        if (batchFiles.length === 0) {
          onError("Please select at least one image file for batch analysis.");
          return;
        }
        const results = await apiClient.analyzeBatch(batchFiles, sourceType);
        if (results.length > 0) {
          onAnalysisComplete(results[results.length - 1]);
        }
        return;
      }

      if (!primaryFile) {
        onError("Please select a primary image or video file to analyze.");
        return;
      }

      if (mode === "video") {
        const res = await apiClient.analyzeVideo({
          file: primaryFile,
          label,
          latitude,
          longitude,
          altitudeM,
        });
        onAnalysisComplete(res);
        return;
      }

      if (mode === "before_after" && !afterFile) {
        onError("Please select both a Before image and an After disaster image.");
        return;
      }

      const res = await apiClient.analyzeImage({
        file: primaryFile,
        afterFile: mode === "before_after" ? afterFile : null,
        sourceType: mode === "before_after" ? "before_after_pair" : sourceType,
        label,
        latitude,
        longitude,
        altitudeM,
        gimbalPitchDeg,
        yawDeg,
        hfovDeg,
      });
      onAnalysisComplete(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Upload analysis failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-label="Disaster Analysis Upload" className="space-y-6">
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <h2 className="text-base font-bold text-white">
          Multisource Disaster Media Ingestion
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Upload UAV images, satellite imagery, before-and-after pairs, batch frames,
          or drone videos. EXIF GPS is extracted automatically; optional telemetry below
          supplements images lacking embedded EXIF tags.
        </p>

        <div className="mt-4 flex flex-wrap gap-2" role="tablist" aria-label="Upload mode">
          {[
            { id: "single", label: "Single Image", icon: ImagePlus },
            { id: "before_after", label: "Before & After Pair", icon: Layers },
            { id: "video", label: "Drone Video", icon: Film },
            { id: "batch", label: "Batch Images", icon: Upload },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = mode === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setMode(tab.id as typeof mode)}
                className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                  active
                    ? "border-emergency-orange bg-emergency-orange/15 text-emergency-yellow"
                    : "border-navy-600 bg-navy-800 text-slate-300 hover:bg-navy-700"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {tab.label}
              </button>
            );
          })}
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label htmlFor="session-label" className="block text-xs font-semibold text-slate-300">
                Analysis Label (optional)
              </label>
              <input
                id="session-label"
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="e.g., Sector 4 Coastal Flood Survey"
                className="mt-1.5 w-full rounded-lg border border-navy-600 bg-navy-800 px-3 py-2 text-sm text-white placeholder-slate-500"
              />
            </div>

            {mode !== "video" && mode !== "before_after" && (
              <div>
                <label htmlFor="source-type" className="block text-xs font-semibold text-slate-300">
                  Imagery Source Type
                </label>
                <select
                  id="source-type"
                  value={sourceType}
                  onChange={(e) => setSourceType(e.target.value as SourceType)}
                  className="mt-1.5 w-full rounded-lg border border-navy-600 bg-navy-800 px-3 py-2 text-sm text-white"
                >
                  <option value="drone_image">UAV / Drone Image</option>
                  <option value="satellite_image">Satellite Imagery</option>
                </select>
              </div>
            )}
          </div>

          {mode === "batch" ? (
            <div>
              <label htmlFor="batch-files" className="block text-xs font-semibold text-slate-300">
                Select Multiple Images (JPG, PNG, WEBP, BMP)
              </label>
              <input
                id="batch-files"
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.webp,.bmp"
                onChange={(e) => setBatchFiles(Array.from(e.target.files ?? []))}
                className="mt-1.5 block w-full rounded-lg border border-navy-600 bg-navy-800 p-2 text-sm text-slate-200 file:mr-3 file:rounded-md file:border-0 file:bg-emergency-orange file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-navy-950"
              />
              {batchFiles.length > 0 && (
                <p className="mt-1 text-xs text-slate-400">
                  {batchFiles.length} file(s) selected.
                </p>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label htmlFor="primary-file" className="block text-xs font-semibold text-slate-300">
                  {mode === "before_after"
                    ? "Before-Disaster Image"
                    : mode === "video"
                    ? "Drone Video File (MP4, AVI, MOV, MKV, WEBM)"
                    : "Disaster Image (JPG, PNG, WEBP, BMP)"}
                </label>
                <input
                  id="primary-file"
                  type="file"
                  accept={
                    mode === "video"
                      ? ".mp4,.avi,.mov,.mkv,.webm"
                      : ".jpg,.jpeg,.png,.webp,.bmp"
                  }
                  onChange={(e) => setPrimaryFile(e.target.files?.[0] ?? null)}
                  className="mt-1.5 block w-full rounded-lg border border-navy-600 bg-navy-800 p-2 text-sm text-slate-200 file:mr-3 file:rounded-md file:border-0 file:bg-emergency-orange file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-navy-950"
                />
              </div>

              {mode === "before_after" && (
                <div>
                  <label htmlFor="after-file" className="block text-xs font-semibold text-slate-300">
                    After-Disaster Image
                  </label>
                  <input
                    id="after-file"
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp,.bmp"
                    onChange={(e) => setAfterFile(e.target.files?.[0] ?? null)}
                    className="mt-1.5 block w-full rounded-lg border border-navy-600 bg-navy-800 p-2 text-sm text-slate-200 file:mr-3 file:rounded-md file:border-0 file:bg-emergency-orange file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-navy-950"
                  />
                </div>
              )}
            </div>
          )}

          {mode !== "batch" && (
            <fieldset className="rounded-xl border border-navy-700 bg-navy-800/40 p-4">
              <legend className="px-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                Optional UAV GPS &amp; Camera Telemetry (if not in EXIF)
              </legend>
              <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div>
                  <label htmlFor="lat-input" className="block text-[11px] text-slate-400">
                    Latitude
                  </label>
                  <input
                    id="lat-input"
                    type="number"
                    step="any"
                    value={latitude}
                    onChange={(e) => setLatitude(e.target.value)}
                    placeholder="e.g. 13.0785"
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="lon-input" className="block text-[11px] text-slate-400">
                    Longitude
                  </label>
                  <input
                    id="lon-input"
                    type="number"
                    step="any"
                    value={longitude}
                    onChange={(e) => setLongitude(e.target.value)}
                    placeholder="e.g. 80.2685"
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="alt-input" className="block text-[11px] text-slate-400">
                    Altitude AGL (m)
                  </label>
                  <input
                    id="alt-input"
                    type="number"
                    step="any"
                    value={altitudeM}
                    onChange={(e) => setAltitudeM(e.target.value)}
                    placeholder="e.g. 85"
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="pitch-input" className="block text-[11px] text-slate-400">
                    Pitch (deg)
                  </label>
                  <input
                    id="pitch-input"
                    type="number"
                    step="any"
                    value={gimbalPitchDeg}
                    onChange={(e) => setGimbalPitchDeg(e.target.value)}
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="yaw-input" className="block text-[11px] text-slate-400">
                    Yaw (deg)
                  </label>
                  <input
                    id="yaw-input"
                    type="number"
                    step="any"
                    value={yawDeg}
                    onChange={(e) => setYawDeg(e.target.value)}
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="hfov-input" className="block text-[11px] text-slate-400">
                    HFOV (deg)
                  </label>
                  <input
                    id="hfov-input"
                    type="number"
                    step="any"
                    value={hfovDeg}
                    onChange={(e) => setHfovDeg(e.target.value)}
                    className="mt-1 w-full rounded border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>
              </div>
            </fieldset>
          )}

          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-emergency-orange px-5 py-2.5 text-sm font-bold text-navy-950 transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Running 5-Agent Pipeline..." : "Run Disaster Analysis"}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
