import { useEffect, useRef } from "react";
import L from "leaflet";
import type { AnalysisSessionSummary } from "../../types/api";

interface DisasterMapProps {
  geojson: GeoJSON.FeatureCollection | null;
  session: AnalysisSessionSummary | null;
}

export function DisasterMap({ geojson, session }: DisasterMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [13.0815, 80.2685],
      zoom: 14,
    });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    const bounds: L.LatLngExpression[] = [];

    if (geojson?.features) {
      for (const feat of geojson.features) {
        const props = (feat.properties ?? {}) as Record<string, unknown>;
        const fType = props.feature_type;

        if (feat.geometry.type === "Point") {
          const [lon, lat] = feat.geometry.coordinates as [number, number];
          const latLng: L.LatLngExpression = [lat, lon];
          bounds.push(latLng);

          let color = "#38bdf8";
          let radius = 7;
          let popupHtml = "";

          if (fType === "detection") {
            const cls = String(props.object_class ?? "object");
            color =
              cls === "person"
                ? "#ef4444"
                : cls === "vehicle"
                ? "#f97316"
                : "#eab308";
            radius = cls === "person" ? 8 : 6;
            popupHtml = `
              <div style="font-size:12px;">
                <strong>Detection: ${cls.toUpperCase()}</strong> (${String(props.raw_label)})<br/>
                Confidence: ${(Number(props.confidence ?? 0) * 100).toFixed(1)}%<br/>
                Coords: ${lat.toFixed(6)}, ${lon.toFixed(6)}<br/>
                Time: ${String(props.timestamp ?? "")}<br/>
                Status: ${String(props.georef_status ?? "")}
              </div>`;
          } else if (fType === "risk_zone") {
            const cat = String(props.risk_category ?? "LOW");
            color = cat === "CRITICAL" ? "#dc2626" : cat === "HIGH" ? "#f97316" : "#eab308";
            radius = 14;
            popupHtml = `
              <div style="font-size:12px;">
                <strong>${String(props.zone_name)}</strong> (${cat})<br/>
                Risk Score: ${Number(props.risk_score ?? 0).toFixed(1)}/100<br/>
                People: ${String(props.people_count)} | Damaged: ${String(props.damaged_buildings)}
              </div>`;
          } else if (fType === "facility") {
            const facType = String(props.facility_type ?? "");
            color = facType === "hospital" ? "#22c55e" : facType === "shelter" ? "#06b6d4" : "#a855f7";
            radius = 9;
            popupHtml = `
              <div style="font-size:12px;">
                <strong>${String(props.name)}</strong><br/>
                Type: ${facType.toUpperCase()} | Capacity: ${String(props.capacity ?? "N/A")}
              </div>`;
          }

          L.circleMarker(latLng, {
            radius,
            color: "#070d19",
            weight: 2,
            fillColor: color,
            fillOpacity: fType === "risk_zone" ? 0.35 : 0.9,
          })
            .bindPopup(popupHtml)
            .addTo(group);
        } else if (feat.geometry.type === "LineString") {
          const coords = (feat.geometry.coordinates as [number, number][]).map(
            ([lon, lat]) => [lat, lon] as L.LatLngExpression
          );
          const access = String(props.access_status ?? "accessible");
          const color =
            access === "blocked"
              ? "#ef4444"
              : access === "partially_flooded"
              ? "#f97316"
              : "#22c55e";
          L.polyline(coords, {
            color,
            weight: 4,
            dashArray: access === "blocked" ? "6 6" : undefined,
            opacity: 0.85,
          })
            .bindPopup(
              `<strong>${String(props.name)}</strong><br/>Status: ${access.toUpperCase()}`
            )
            .addTo(group);
        }
      }
    }

    // Overlay proposed rescue routes
    if (session?.recommendations) {
      for (const rec of session.recommendations) {
        if (rec.route_coordinates && rec.route_coordinates.length >= 2) {
          const pts = rec.route_coordinates.map(
            ([lat, lon]) => [lat, lon] as L.LatLngExpression
          );
          L.polyline(pts, {
            color: "#38bdf8",
            weight: 3,
            dashArray: "8 6",
          })
            .bindPopup(
              `<strong>Proposed Rescue Route</strong><br/>Target: ${rec.zone_name}<br/>${rec.suggested_route}`
            )
            .addTo(group);
        }
      }
    }

    if (bounds.length > 0) {
      map.fitBounds(L.latLngBounds(bounds).pad(0.2), { maxZoom: 16 });
    }
  }, [geojson, session]);

  return (
    <div className="space-y-3">
      <div
        ref={containerRef}
        aria-label="Interactive Geospatial Disaster Map"
        className="h-[460px] w-full rounded-xl border border-navy-700"
      />
      <div className="flex flex-wrap gap-4 text-xs text-slate-300">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-red-500" /> People / Blocked Roads
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-orange-500" /> Vehicles / Flooded Roads
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-yellow-500" /> Buildings
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-emerald-500" /> Hospitals / Open Roads
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-cyan-500" /> Shelters &amp; Proposed Routes
        </span>
      </div>
    </div>
  );
}
