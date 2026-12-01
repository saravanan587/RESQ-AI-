import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Globe } from "lucide-react";
import type { AnalysisSessionSummary } from "../../types/api";
import { apiClient } from "../../services/apiClient";

interface ReportsViewProps {
  session: AnalysisSessionSummary | null;
}

export function ReportsView({ session }: ReportsViewProps) {
  const [summaryJson, setSummaryJson] = useState<string>("");
  const [loadingSummary, setLoadingSummary] = useState(false);

  if (!session) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
        Run an analysis first to generate downloadable CSV, GeoJSON, annotated media, and response plan reports.
      </div>
    );
  }

  const sid = encodeURIComponent(session.session_id);

  async function handlePreviewSummary() {
    if (!session) return;
    setLoadingSummary(true);
    try {
      const data = await apiClient.getSummaryReport(session.session_id);
      setSummaryJson(JSON.stringify(data, null, 2));
    } finally {
      setLoadingSummary(false);
    }
  }

  return (
    <section aria-label="Reports and Exports" className="space-y-6">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        <a
          href={`/api/reports/csv?session_id=${sid}`}
          download
          className="flex items-start gap-3 rounded-xl border border-navy-700 bg-navy-900 p-5 transition hover:border-emergency-orange"
        >
          <FileSpreadsheet className="h-6 w-6 shrink-0 text-emergency-green" aria-hidden="true" />
          <div>
            <p className="text-sm font-bold text-white">CSV Detection Report</p>
            <p className="mt-1 text-xs text-slate-400">
              Object ID, class, confidence, bounding box, lat/lon, timestamp, and georeferencing status.
            </p>
          </div>
        </a>

        <a
          href={`/api/reports/geojson?session_id=${sid}`}
          download
          className="flex items-start gap-3 rounded-xl border border-navy-700 bg-navy-900 p-5 transition hover:border-emergency-orange"
        >
          <Globe className="h-6 w-6 shrink-0 text-emergency-cyan" aria-hidden="true" />
          <div>
            <p className="text-sm font-bold text-white">RFC 7946 GeoJSON Export</p>
            <p className="mt-1 text-xs text-slate-400">
              Valid [longitude, latitude] geometry for detections, risk zones, roads, and facilities.
            </p>
          </div>
        </a>

        <a
          href={`/api/reports/plan?session_id=${sid}`}
          download
          className="flex items-start gap-3 rounded-xl border border-navy-700 bg-navy-900 p-5 transition hover:border-emergency-orange"
        >
          <FileText className="h-6 w-6 shrink-0 text-emergency-yellow" aria-hidden="true" />
          <div>
            <p className="text-sm font-bold text-white">Emergency Response Plan (.md)</p>
            <p className="mt-1 text-xs text-slate-400">
              Structured situation summary, prioritized risk sectors, and proposed allocations.
            </p>
          </div>
        </a>

        {session.annotated_file_url && (
          <a
            href={session.annotated_file_url}
            download
            className="flex items-start gap-3 rounded-xl border border-navy-700 bg-navy-900 p-5 transition hover:border-emergency-orange"
          >
            <Download className="h-6 w-6 shrink-0 text-emergency-orange" aria-hidden="true" />
            <div>
              <p className="text-sm font-bold text-white">
                Annotated {session.source_type === "drone_video" ? "Video" : "Image"}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Download rendered bounding-box detection media output.
              </p>
            </div>
          </a>
        )}
      </div>

      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200">
              Disaster Assessment JSON Summary
            </h2>
            <p className="text-xs text-slate-400">
              Complete structured payload combining all 5 agent outputs.
            </p>
          </div>
          <button
            type="button"
            disabled={loadingSummary}
            onClick={handlePreviewSummary}
            className="rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white ring-1 ring-navy-600 hover:bg-navy-700"
          >
            {loadingSummary ? "Loading..." : "Load Summary Preview"}
          </button>
        </div>

        {summaryJson && (
          <pre className="mt-4 max-h-96 overflow-auto rounded-lg border border-navy-700 bg-navy-950 p-4 text-xs text-slate-200">
            {summaryJson}
          </pre>
        )}
      </div>
    </section>
  );
}
