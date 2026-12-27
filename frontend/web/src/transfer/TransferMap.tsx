import { useEffect, useMemo, useRef, useState } from "react";
import { GeoJSONSource, LngLatBounds, Map as MlMap, Marker, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";

setWorkerUrl(workerUrl);

export type MapPin = {
  id: string;
  lat: number;
  lon: number;
  kind: "ambulance" | "sending" | "receiving" | "fleet" | "fleet-busy";
  stale?: boolean;
  label: string;
  text?: string;
};

export type MapCircle = {
  lat: number;
  lon: number;
  radius_m: number;
  label?: string;
};

function circlePolygon(lat: number, lon: number, radiusM: number, steps = 48) {
  const latRad = (lat * Math.PI) / 180;
  const dLat = radiusM / 111320;
  const dLon = radiusM / (111320 * Math.max(0.2, Math.cos(latRad)));
  const ring: [number, number][] = [];
  for (let i = 0; i <= steps; i++) {
    const theta = (i / steps) * 2 * Math.PI;
    ring.push([lon + dLon * Math.cos(theta), lat + dLat * Math.sin(theta)]);
  }
  return {
    type: "FeatureCollection" as const,
    features: [{
      type: "Feature" as const,
      properties: {},
      geometry: { type: "Polygon" as const, coordinates: [ring] },
    }],
  };
}

const EMPTY_FC = { type: "FeatureCollection" as const, features: [] };

function palette(night: boolean) {
  return night
    ? { bg: "#101a2b", road: "#2f4160", major: "#506a99", text: "#dbe4f3", halo: "#101a2b" }
    : { bg: "#f4f6fa", road: "#d4dae4", major: "#9ea9bc", text: "#263855", halo: "#ffffff" };
}

/** Local-roads-only MapLibre view: zero external tiles or CDN requests (100% CSP compliant). */
export function TransferMap({
  roads,
  pins,
  circle,
  night,
  height = 280,
  label = "Transfer map",
}: {
  roads: unknown;
  pins: MapPin[];
  circle?: MapCircle | null;
  night: boolean;
  height?: number;
  label?: string;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const fitKeyRef = useRef<string>("");
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  const pinSummary = useMemo(
    () => pins.map((p) => `${p.id}:${p.lat.toFixed(5)}:${p.lon.toFixed(5)}:${p.kind}:${p.stale ? 1 : 0}:${p.text ?? ""}`).join("|"),
    [pins],
  );
  const circleKey = circle ? `${circle.lat.toFixed(5)}:${circle.lon.toFixed(5)}:${circle.radius_m}` : "";

  useEffect(() => {
    if (!containerRef.current || !roads) return;
    const c = palette(night);
    let m: MlMap;
    try {
      m = new MlMap({
        container: containerRef.current,
        attributionControl: false,
        center: [77.215, 28.568],
        zoom: 12,
        style: {
          version: 8,
          sources: {
            roads: { type: "geojson", data: roads as any },
            alertArea: { type: "geojson", data: EMPTY_FC },
          },
          layers: [
            { id: "bg", type: "background", paint: { "background-color": c.bg } },
            {
              id: "roads",
              type: "line",
              source: "roads",
              paint: {
                "line-color": ["case", ["in", ["get", "kind"], ["literal", ["trunk", "primary", "secondary"]]], c.major, c.road],
                "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.7, 16, 3],
              },
            },
            {
              id: "alert-fill",
              type: "fill",
              source: "alertArea",
              paint: { "fill-color": "#d97706", "fill-opacity": night ? 0.28 : 0.22 },
            },
            {
              id: "alert-outline",
              type: "line",
              source: "alertArea",
              paint: { "line-color": "#d97706", "line-width": 2.5, "line-dasharray": [2, 1.5] },
            },
            {
              id: "names-major",
              type: "symbol",
              source: "roads",
              minzoom: 12.2,
              filter: ["all", ["!=", ["get", "name"], ""], ["in", ["get", "kind"], ["literal", ["trunk", "primary", "secondary"]]]],
              layout: {
                "symbol-placement": "line",
                "text-field": ["get", "name"],
                "text-font": ["sans-serif"],
                "text-size": 12,
                "symbol-spacing": 300,
              },
              paint: { "text-color": c.text, "text-halo-color": c.halo, "text-halo-width": 2 },
            },
          ],
        },
      });
    } catch {
      setFailed(true);
      return;
    }
    m.on("load", () => setLoaded(true));
    mapRef.current = m;
    fitKeyRef.current = "";
    return () => {
      m.remove();
      mapRef.current = null;
      setLoaded(false);
    };
  }, [roads, night]);

  useEffect(() => {
    const m = mapRef.current;
    if (!loaded || !m) return;
    const src = m.getSource("alertArea") as GeoJSONSource | undefined;
    if (src) {
      src.setData(circle ? circlePolygon(circle.lat, circle.lon, circle.radius_m) : EMPTY_FC);
    }
  }, [loaded, circleKey]);

  useEffect(() => {
    const m = mapRef.current;
    markersRef.current.forEach((mk) => mk.remove());
    markersRef.current = [];
    if (!loaded || !m) return;

    for (const p of pins) {
      const el = document.createElement("div");
      const cls = p.stale ? "t-pin stale" : `t-pin ${p.kind}`;
      el.className = cls;
      const glyph = p.kind === "receiving" ? "H" : p.kind === "sending" ? "S" : "✚";
      el.textContent = glyph;
      el.title = p.label;
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", p.label);
      if (p.text) {
        const tag = document.createElement("span");
        tag.className = "t-pin-label";
        tag.textContent = p.text;
        el.append(tag);
      }
      markersRef.current.push(new Marker({ element: el }).setLngLat([p.lon, p.lat]).addTo(m));
    }

    const fitTargets: [number, number][] = pins.map((p) => [p.lon, p.lat]);
    if (circle) {
      const d = circle.radius_m / 111320;
      fitTargets.push([circle.lon - d, circle.lat - d], [circle.lon + d, circle.lat + d]);
    }
    const structuralKey = `${pins.map((p) => p.id).sort().join(",")}|${circle ? "circle" : ""}`;
    if (fitTargets.length > 0 && fitKeyRef.current !== structuralKey) {
      fitKeyRef.current = structuralKey;
      const bounds = fitTargets.reduce(
        (b, ll) => b.extend(ll),
        new LngLatBounds(fitTargets[0], fitTargets[0]),
      );
      m.fitBounds(bounds, { padding: 48, maxZoom: 15, animate: false });
    }
  }, [loaded, pinSummary, circleKey]);

  return (
    <div className="t-map-wrap" style={{ height }}>
      {!roads && !failed && <div className="t-map-overlay">Loading pilot road map…</div>}
      {failed && (
        <div className="t-map-overlay t-map-err">
          Map unavailable on this browser. Coordinates and text status below still update live.
        </div>
      )}
      <div ref={containerRef} className="t-map-canvas" role="region" aria-label={label} />
      <div className="t-map-credit">© OpenStreetMap · Delhi Transport Stack (local roads only)</div>
    </div>
  );
}
