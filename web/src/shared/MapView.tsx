import { useEffect, useRef, useState } from "react";
import { GeoJSONSource, LngLatBounds, Map as MlMap, Marker, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";

setWorkerUrl(workerUrl);

export type LatLon = [number, number];
export type Line = { coords: LatLon[]; kind: "route" | "offer" | "closed" | "partial" | "uncertain" };
export type Dot = { at: LatLon; kind: "ambulance" | "goal" | "report" | "gate"; label: string };

const lngLat = ([lat, lon]: LatLon): [number, number] => [lon, lat];
const collection = (lines: Line[]) => ({
  type: "FeatureCollection" as const,
  features: lines.map((l) => ({
    type: "Feature" as const,
    properties: { kind: l.kind },
    geometry: { type: "LineString" as const, coordinates: l.coords.map(lngLat) },
  })),
});

function colours(night: boolean) {
  return night
    ? { bg: "#101a2b", road: "#31415e", major: "#4d6189", raised: "#8a7440" }
    : { bg: "#f5f6f8", road: "#d3d7de", major: "#a9b1bf", raised: "#cfa95e" };
}

/** Our own road data only: no outside tiles, fonts or keys. onReady runs once the given lines are on screen. */
export default function MapView({ roads, lines, dots, fit, night, label, onPick, onReady, stamp }: {
  roads: any;
  lines: Line[];
  dots: Dot[];
  fit?: { key: string; coords: LatLon[] };
  night: boolean;
  label: string;
  onPick?: (at: LatLon) => void;
  onReady?: () => void;
  stamp?: number; // changes when the route version does, even if its shape is the same
}) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<MlMap | null>(null);
  const markers = useRef<Marker[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const pick = useRef(onPick);
  pick.current = onPick;

  useEffect(() => {
    if (!box.current || !roads) return;
    const c = colours(night);
    let m: MlMap;
    try {
      m = new MlMap({
        container: box.current,
        attributionControl: false,
        center: [77.20997, 28.56454],
        zoom: 12.5,
        style: {
          version: 8,
          sources: {
            roads: { type: "geojson", data: roads },
            lines: { type: "geojson", data: collection([]) },
          },
          layers: [
            { id: "bg", type: "background", paint: { "background-color": c.bg } },
            { id: "roads", type: "line", source: "roads", paint: {
              "line-color": ["case", ["get", "raised"], c.raised,
                ["in", ["get", "kind"], ["literal", ["trunk", "primary", "secondary"]]], c.major, c.road],
              "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.6, 16, 3] } },
            ...(["offer", "route", "uncertain", "partial", "closed"] as const).map((kind) => ({
              id: kind, type: "line" as const, source: "lines", filter: ["==", ["get", "kind"], kind] as any,
              layout: { "line-cap": "round" as const, "line-join": "round" as const },
              paint: {
                "line-color": { offer: "#7a4fd0", route: night ? "#5aa0ff" : "#1f5fd0", uncertain: "#2f7fd6",
                  partial: "#d98a00", closed: "#d0202f" }[kind],
                "line-width": kind === "closed" ? 9 : kind === "route" ? 6 : 5,
                ...(kind === "offer" || kind === "uncertain" ? { "line-dasharray": [2, 1.5] } : {}),
              },
            })),
          ],
        },
      });
    } catch {
      setFailed(true);
      return;
    }
    m.on("load", () => setLoaded(true));
    m.on("click", (e) => pick.current?.([e.lngLat.lat, e.lngLat.lng]));
    map.current = m;
    return () => { m.remove(); map.current = null; setLoaded(false); };
  }, [roads, night]);

  useEffect(() => {
    const m = map.current;
    if (!loaded || !m) { if (failed) onReady?.(); return; }
    (m.getSource("lines") as GeoJSONSource).setData(collection(lines));
    if (onReady) m.once("idle", () => onReady());
    m.triggerRepaint();
  }, [loaded, failed, stamp, JSON.stringify(lines)]);

  useEffect(() => {
    const m = map.current;
    markers.current.forEach((x) => x.remove());
    markers.current = [];
    if (!loaded || !m) return;
    for (const d of dots) {
      const el = document.createElement("div");
      el.className = `dot ${d.kind}`;
      el.textContent = d.kind === "goal" ? "H" : d.kind === "report" ? "!" : d.kind === "gate" ? "G" : "✚";
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", d.label);
      markers.current.push(new Marker({ element: el }).setLngLat(lngLat(d.at)).addTo(m));
    }
  }, [loaded, JSON.stringify(dots)]);

  useEffect(() => {
    const m = map.current;
    if (!loaded || !m || !fit?.coords.length) return;
    const bounds = fit.coords.reduce((b, p) => b.extend(lngLat(p)), new LngLatBounds(lngLat(fit.coords[0]), lngLat(fit.coords[0])));
    m.fitBounds(bounds, { padding: 40, maxZoom: 16, animate: false });
  }, [loaded, fit?.key]);

  return (
    <div className="map-wrap">
      {!roads && <p className="map-note" role="status">Loading map…</p>}
      {failed && <p className="map-note error" role="alert">The map cannot be drawn on this device. The written instructions still work.</p>}
      <div ref={box} className="map" role="region" aria-label={label} data-ready={loaded} />
      <p className="credit">Map © OpenStreetMap contributors · Bus speeds: Delhi Transport Stack</p>
    </div>
  );
}
