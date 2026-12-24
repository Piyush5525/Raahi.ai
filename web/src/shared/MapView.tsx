import { useEffect, useRef, useState } from "react";
import { GeoJSONSource, LngLatBounds, Map as MlMap, Marker, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";

setWorkerUrl(workerUrl);

export type LatLon = [number, number];
export type Line = { coords: LatLon[]; kind: "route" | "old" | "offer" | "closed" | "partial" | "uncertain" };
export type Dot = {
  at: LatLon; kind: "ambulance" | "goal" | "report" | "gate" | "closure" | "arrow"; label: string;
  bearing?: number | null; // direction of travel, degrees from north
  upright?: boolean; // turn only the arrow, so words beside it stay level (for a map that is north up)
  text?: string; // written beside the mark
};
export type Place = { name: string; at: LatLon };

const KEY_PLACE = /AIIMS|Safdarjung|Trauma/i; // hospitals named on the map (ASSUMPTION: the ones a crew knows)
const degrees = (a: LatLon, b: LatLon) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** A few hospital names: short ones, not on top of each other or of the destination (0.005 degrees is ~500 m). */
export function keyPlaces(hospitals: any[], avoid?: LatLon): Place[] {
  const out: Place[] = [];
  const short = hospitals.filter((h) => !h.check && KEY_PLACE.test(h.name) && h.name.length <= 26) // never a doubtful entry
    .sort((a, b) => a.name.length - b.name.length);
  for (const h of short) {
    const at: LatLon = [h.lat, h.lon];
    if (![...out.map((p) => p.at), ...(avoid ? [avoid] : [])].some((other) => degrees(at, other) < 0.005)) out.push({ name: h.name, at });
  }
  return out;
}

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
    ? { bg: "#101a2b", road: "#31415e", major: "#4d6189", text: "#dbe4f3", halo: "#101a2b" }
    : { bg: "#f5f6f8", road: "#d3d7de", major: "#a9b1bf", text: "#33415c", halo: "#ffffff" };
}

/** Our own road data only: no outside tiles, fonts or keys. onReady runs once the given lines are on screen. */
/** Where a closure mark may sit, in pixels from its true place, nearest first. */
const SPOTS = [[0, 0], [24, 0], [-24, 0], [0, -24], [0, 24], [36, 0], [-36, 0], [26, -26], [-26, -26], [0, -36]];
/** Pixels from a point to a piece of line. */
function away(x: number, y: number, a: { x: number; y: number }, b: { x: number; y: number }) {
  const dx = b.x - a.x, dy = b.y - a.y, long = dx * dx + dy * dy;
  const t = long ? Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / long)) : 0;
  return Math.hypot(x - a.x - t * dx, y - a.y - t * dy);
}

export default function MapView({ roads, lines, dots, fit, follow, places, night, label, onPick, onReady, stamp }: {
  roads: any;
  lines: Line[];
  dots: Dot[];
  fit?: { key: string; coords: LatLon[] };
  follow?: { at: LatLon; bearing: number | null } | null; // keep the vehicle in the lower third, travel up
  places?: Place[]; // a few names worth knowing, such as large hospitals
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
              "line-color": ["case", ["in", ["get", "kind"], ["literal", ["trunk", "primary", "secondary"]]], c.major, c.road],
              "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.6, 16, 3] } },
            ...(["old", "offer", "route", "uncertain", "partial", "closed"] as const).map((kind) => ({
              id: kind, type: "line" as const, source: "lines", filter: ["==", ["get", "kind"], kind] as any,
              layout: { "line-cap": "round" as const, "line-join": "round" as const },
              paint: {
                "line-color": { old: night ? "#8b96ab" : "#6b778c", offer: "#7a4fd0", route: night ? "#5aa0ff" : "#1f5fd0", uncertain: "#2f7fd6",
                  partial: "#d98a00", closed: "#d0202f" }[kind],
                "line-width": kind === "closed" ? 9 : kind === "route" ? 7 : 5,
                ...(kind === "old" ? { "line-opacity": 0.85 } : {}),
                ...(kind === "old" || kind === "offer" || kind === "uncertain" ? { "line-dasharray": [2, 1.5] } : {}),
              },
            })),
            // road names, written with the device's own fonts: main roads first, side streets only close up
            ...([["names-major", 12.5, ["trunk", "primary", "secondary"]], ["names-minor", 15, ["tertiary"]],
              ["names-street", 16, ["residential", "unclassified", "living_street", "service"]]] as const)
              .map(([id, minzoom, kinds]) => ({
                id, type: "symbol" as const, source: "roads", minzoom,
                filter: ["all", ["!=", ["get", "name"], ""], ["in", ["get", "kind"], ["literal", kinds]]] as any,
                layout: { "symbol-placement": "line" as const, "text-field": ["get", "name"] as any,
                  "text-font": ["sans-serif"], "text-size": 13, "symbol-spacing": 320, "text-max-angle": 35 },
                paint: { "text-color": c.text, "text-halo-color": c.halo, "text-halo-width": 2 },
              })),
          ],
        },
      });
    } catch {
      setFailed(true);
      return;
    }
    m.on("load", () => setLoaded(true));
    // for the browser tests: where the camera is and where on the screen the vehicle is
    m.on("moveend", (e: any) => {
      const el = box.current;
      if (!el) return;
      el.dataset.zoom = m.getZoom().toFixed(1);
      el.dataset.bearing = String(Math.round((m.getBearing() + 360) % 360));
      if (e.heading !== undefined) el.dataset.heading = e.heading; // written together with the bearing it belongs to
    });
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
    const closures: { marker: Marker; el: HTMLElement; at: [number, number] }[] = [];
    for (const d of dots) {
      const el = document.createElement("div");
      const headed = d.bearing !== undefined && d.bearing !== null;
      el.className = `dot ${d.kind}${headed ? " headed" : ""}`;
      el.textContent = { goal: "H", report: "!", gate: "G", closure: "✕", ambulance: headed ? "" : "✚", arrow: "" }[d.kind];
      if (headed) el.insertAdjacentHTML("afterbegin", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2 4 21l8-5 8 5z"/></svg>');
      if (d.text) {
        const words = document.createElement("span");
        words.className = "dot-text";
        words.textContent = d.text;
        el.append(words);
      }
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", d.label);
      if (d.kind === "closure") el.style.zIndex = "3"; // nothing may lie over the word "Closed"
      if (headed && d.upright) el.querySelector("svg")!.style.transform = `rotate(${d.bearing}deg)`;
      const turns = headed && !d.upright;
      const marker = new Marker({ element: el, rotationAlignment: turns ? "map" : "viewport", rotation: turns ? d.bearing! : 0 });
      markers.current.push(marker.setLngLat(lngLat(d.at)).addTo(m));
      if (d.kind === "closure") closures.push({ marker, el, at: lngLat(d.at) });
    }
    for (const p of places ?? []) {
      const el = document.createElement("div");
      el.className = "place";
      el.textContent = p.name;
      markers.current.push(new Marker({ element: el, anchor: "top" }).setLngLat(lngLat(p.at)).addTo(m));
    }
    // a place name gives way to a closure mark, wherever the camera moves
    const declutter = () => {
      const root = box.current;
      if (!root) return;
      // a closure mark steps aside, a little way, rather than lie on the route to be driven
      const route = lines.filter((l) => l.kind === "route").map((l) => l.coords.map((p) => m.project(lngLat(p))));
      for (const c of closures) {
        const here = m.project(c.at);
        const clear = ([x, y]: number[]) => route.every((path) => path.every((b, i) => i === 0
          || (away(here.x + x, here.y + y, path[i - 1], b) >= 20 && away(here.x + x, here.y + y + 28, path[i - 1], b) >= 14)));
        const spot = SPOTS.find(clear);
        c.marker.setOffset((spot ?? SPOTS[0]) as [number, number]);
        c.el.dataset.clear = spot ? "yes" : "no";
      }
      const marks = [...root.querySelectorAll(".dot.closure, .dot.closure .dot-text")].map((x) => x.getBoundingClientRect());
      root.querySelectorAll<HTMLElement>(".place").forEach((place) => {
        const a = place.getBoundingClientRect();
        const covers = marks.some((b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom);
        place.style.visibility = covers ? "hidden" : "";
      });
    };
    m.on("render", declutter);
    m.triggerRepaint();
    return () => { m.off("render", declutter); };
  }, [loaded, JSON.stringify(dots), JSON.stringify(places), JSON.stringify(lines)]);

  useEffect(() => {
    const m = map.current;
    if (!loaded || !m || follow || !fit?.coords.length) return;
    const bounds = fit.coords.reduce((b, p) => b.extend(lngLat(p)), new LngLatBounds(lngLat(fit.coords[0]), lngLat(fit.coords[0])));
    m.resize(); // the map's box may have just grown or shrunk
    const room = Math.min(40, Math.max(8, m.getContainer().clientHeight / 6));
    m.setPadding({ top: 0, bottom: 0, left: 0, right: 0 });
    // the driver's buttons lie over the foot of the map, except while a route change is being shown
    const buttons = m.getContainer().closest(".stage")?.querySelector<HTMLElement>(".over-bottom");
    const under = buttons?.offsetHeight ? 56 : 0;
    // message bars lie over the head of the driver's map: nothing that matters may be behind them
    const bars = m.getContainer().closest(".stage")?.querySelector<HTMLElement>(".over-top")?.offsetHeight ?? 0;
    // top and bottom must leave some map between them, or the map library refuses to move at all
    const height = m.getContainer().clientHeight;
    const top = Math.min(room + 24 + bars, height * 0.5);
    const bottom = Math.max(0, Math.min(room + 24 + under, height - top - 70));
    m.fitBounds(bounds, { padding: { top, bottom, left: room + 12, right: room + 12 }, maxZoom: 16, bearing: 0, animate: false });
  }, [loaded, fit?.key, !!follow]);

  useEffect(() => {
    const m = map.current;
    if (!loaded || !m || !follow) return;
    const height = m.getContainer().clientHeight;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // padding at the top puts the centre, and so the vehicle, two thirds of the way down
    m.easeTo({ center: lngLat(follow.at), zoom: 16.3, bearing: follow.bearing ?? 0,
      padding: { top: Math.round(height * 0.4), bottom: 0, left: 0, right: 0 }, duration: still ? 0 : 500 },
      { heading: follow.bearing === null ? "unknown" : String(Math.round(follow.bearing)) });
  }, [loaded, follow?.at[0], follow?.at[1], follow?.bearing, !!follow]);

  return (
    <div className="map-wrap">
      {!roads && <p className="map-note" role="status">Loading map…</p>}
      {failed && <p className="map-note error" role="alert">The map cannot be drawn on this device. The written instructions still work.</p>}
      <div ref={box} className="map" role="region" aria-label={label} data-ready={loaded} data-follow={!!follow} />
      <p className="credit">© OpenStreetMap · Delhi Transport Stack</p>
    </div>
  );
}
