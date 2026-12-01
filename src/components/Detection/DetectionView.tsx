import { Download } from "lucide-react";
import type { AnalysisSessionSummary } from "../../types/api";
import { AccessibleTable } from "../common/AccessibleTable";

interface DetectionViewProps {
  session: AnalysisSessionSummary | null;
}

export function DetectionView({ session }: DetectionViewProps) {
  if (!session) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
        Run a disaster analysis or demonstration first to inspect object detections.
      </div>
    );
  }

  const isVideo = session.source_type === "drone_video";

  return (
    <section aria-label="Image and Video Detection Results" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-700 bg-navy-900 p-4">
        <div>
          <h2 className="text-base font-bold text-white">{session.label}</h2>
          <p className="text-xs text-slate-400">
            Source: {session.source_type} • Processing Time:{" "}
            {session.processing_time_ms.toFixed(1)} ms • Total Detections:{" "}
            {session.detections.length}
          </p>
        </div>
        {session.annotated_file_url && (
          <a
            href={session.annotated_file_url}
            download
            className="inline-flex items-center gap-2 rounded-lg bg-emergency-orange px-3 py-2 text-xs font-semibold text-navy-950 hover:bg-amber-400"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Download Annotated {isVideo ? "Video" : "Image"}
          </a>
        )}
      </div>

      {isVideo ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <h3 className="mb-3 text-sm font-bold text-slate-200">
              Annotated Drone Video Output
            </h3>
            {session.annotated_file_url ? (
              <video
                controls
                className="w-full rounded-lg border border-navy-700 bg-black"
                src={session.annotated_file_url}
              >
                Your browser does not support embedded video playback. Use the download link above.
              </video>
            ) : (
              <p className="text-xs text-slate-400">No annotated video URL available.</p>
            )}
          </div>

          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <h3 className="mb-3 text-sm font-bold text-slate-200">
              Frame-Level Detection Timeline
            </h3>
            <AccessibleTable
              caption="Sampled drone video frame detections"
              rows={session.frame_detections}
              rowKey={(r) => String(r.frame_index)}
              columns={[
                { key: "frame", header: "Frame #", render: (r) => r.frame_index },
                {
                  key: "ts",
                  header: "Video Time (s)",
                  render: (r) => `${r.timestamp_sec.toFixed(2)}s`,
                },
                {
                  key: "people",
                  header: "People",
                  render: (r) => r.counts?.person ?? 0,
                },
                {
                  key: "vehicles",
                  header: "Vehicles",
                  render: (r) => r.counts?.vehicle ?? 0,
                },
                {
                  key: "total",
                  header: "Total",
                  render: (r) => r.total_detections,
                },
              ]}
            />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <h3 className="mb-3 text-sm font-bold text-slate-200">
              {session.source_type === "before_after_pair"
                ? "Before-Disaster Image"
                : "Original Uploaded Image"}
            </h3>
            {session.original_file_url && (
              <img
                src={session.original_file_url}
                alt="Original disaster input"
                className="max-h-96 w-full rounded-lg border border-navy-700 object-contain bg-navy-950"
              />
            )}
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <h3 className="mb-3 text-sm font-bold text-slate-200">
              Annotated YOLO Detection Output
            </h3>
            {session.annotated_file_url && (
              <img
                src={session.annotated_file_url}
                alt="Annotated detections with bounding boxes"
                className="max-h-96 w-full rounded-lg border border-navy-700 object-contain bg-navy-950"
              />
            )}
          </div>
        </div>
      )}

      <div>
        <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-200">
          Detection Records ({session.detections.length})
        </h3>
        <AccessibleTable
          caption="Detected objects with confidence scores, bounding boxes, and georeferencing status"
          rows={session.detections}
          rowKey={(d) => d.id}
          emptyMessage="No target objects detected above confidence threshold."
          columns={[
            {
              key: "cls",
              header: "Class",
              render: (d) => (
                <span className="font-semibold capitalize text-white">
                  {d.object_class}{" "}
                  <span className="text-xs font-normal text-slate-400">
                    ({d.raw_label})
                  </span>
                </span>
              ),
            },
            {
              key: "conf",
              header: "Confidence",
              render: (d) => `${(d.confidence * 100).toFixed(1)}%`,
            },
            {
              key: "bbox",
              header: "Bounding Box (px)",
              render: (d) =>
                `[${Math.round(d.bbox.x1)}, ${Math.round(d.bbox.y1)}, ${Math.round(
                  d.bbox.x2
                )}, ${Math.round(d.bbox.y2)}]`,
            },
            {
              key: "coords",
              header: "Coordinates",
              render: (d) =>
                d.latitude !== null && d.longitude !== null
                  ? `${d.latitude.toFixed(6)}, ${d.longitude.toFixed(6)}`
                  : "Unavailable",
            },
            {
              key: "source",
              header: "Detector",
              render: (d) => (
                <span className="rounded bg-navy-800 px-2 py-0.5 text-xs text-slate-300">
                  {d.model_source}
                </span>
              ),
            },
          ]}
        />
      </div>
    </section>
  );
}
