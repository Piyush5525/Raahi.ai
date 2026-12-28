import { bbox as bboxOf } from "@turf/turf";
import type { FeatureCollection } from "geojson";
import { useEffect, useRef, useState } from "react";
import { GeoJSONSource, Map as MlMap, Marker, NavigationControl, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { homeColour, homeMark, KINDS, MapProps } from "./marks";

setWorkerUrl(workerUrl);
const AREAS = ["hospital_site", "possible_enclosure", "hospital_building"];
const none: FeatureCollection = { type: "FeatureCollection", features: [] };

/** Flat map. Our own OpenStreetMap roads only: no outside map pictures. */
export default function Map2D(p: MapProps) {
  const box = useRef<HTMLDivElement>(null), map = useRef<MlMap | null>(null), marks = useRef<Marker[]>([]);
  const [ready, setReady] = useState(false), [failed, setFailed] = useState(false);
  const now = useRef(p);
  now.current = p;

  useEffect(() => {
    let m: MlMap;
    try {
      m = new MlMap({
        container: box.current!, center: [p.config.centre.lon + 0.018, p.config.centre.lat - 0.011], zoom: 12.6, attributionControl: false,
        style: {
          version: 8,
          sources: { roads: { type: "geojson", data: p.roads }, shapes: { type: "geojson", data: p.features }, route: { type: "geojson", data: none } },
          layers: [
            { id: "bg", type: "background", paint: { "background-color": "#f5f6f8" } },
            ...AREAS.map((k) => ({ id: `${k}-fill`, type: "fill" as const, source: "shapes", filter: ["==", ["get", "kind"], k] as any,
              paint: { "fill-color": KINDS[k].colour, "fill-opacity": k === "hospital_building" ? 0.35 : 0.14 } })),
            { id: "roads", type: "line", source: "roads", paint: {
              "line-color": ["case", ["in", ["get", "kind"], ["literal", ["motorway", "trunk", "primary"]]], "#e0b45c", ["==", ["get", "kind"], "secondary"], "#c3c9d4", "#d6dae1"],
              "line-width": ["interpolate", ["linear"], ["zoom"], 11, ["case", ["in", ["get", "kind"], ["literal", ["motorway", "trunk", "primary"]]], 1.6, 0.6], 17, 7] } },
            ...AREAS.map((k) => ({ id: `${k}-line`, type: "line" as const, source: "shapes", filter: ["==", ["get", "kind"], k] as any,
              paint: { "line-color": KINDS[k].colour, "line-width": 2.5, ...(k === "possible_enclosure" ? { "line-dasharray": [2, 2] } : {}) } })),
            { id: "other", type: "line", source: "route", filter: ["==", ["get", "n"], 1], paint: { "line-color": "#6b778c", "line-width": 4, "line-dasharray": [1, 1.5] } },
            { id: "route", type: "line", source: "route", filter: ["==", ["get", "n"], 0], layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#7a4fd0", "line-width": 6, "line-dasharray": [2, 1.2] } },
            { id: "names", type: "symbol", source: "roads", minzoom: 13, filter: ["!=", ["get", "name"], ""],
              layout: { "symbol-placement": "line", "text-field": ["get", "name"], "text-font": ["sans-serif"], "text-size": 12, "symbol-spacing": 350 },
              paint: { "text-color": "#33415c", "text-halo-color": "#fff", "text-halo-width": 2 } },
          ],
        },
      });
    } catch { setFailed(true); return; }
    m.addControl(new NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => setReady(true));
    m.on("click", (e) => {
      now.current.onPlace(e.lngLat.lat, e.lngLat.lng);
      const shown = AREAS.map((k) => `${k}-fill`).filter((id) => m.getLayoutProperty(id, "visibility") !== "none");
      const hit = m.queryRenderedFeatures(e.point, { layers: shown }).sort((a, b) => AREAS.indexOf(b.properties.kind) - AREAS.indexOf(a.properties.kind))[0];
      if (hit) now.current.onPick({ feature: hit.properties.id });
    });
    map.current = m;
    return () => { m.remove(); map.current = null; setReady(false); };
  }, [p.roads, p.config]);

  useEffect(() => {
    const m = map.current;
    if (!m || !ready) return;
    (m.getSource("shapes") as GeoJSONSource).setData(p.features);
    for (const k of AREAS) for (const part of ["fill", "line"]) m.setLayoutProperty(`${k}-${part}`, "visibility", p.layers[KINDS[k].layer] ? "visible" : "none");
    marks.current.forEach((x) => x.remove());
    marks.current = [];
    const put = (lon: number, lat: number, className: string, text: string, label: string, colour: string, tap: () => void, name?: string) => {
      const el = document.createElement("button");
      el.type = "button"; el.className = className; el.setAttribute("aria-label", label); el.title = label; el.style.setProperty("--c", colour);
      const sign = document.createElement("span"); sign.className = "sign"; sign.textContent = text; el.append(sign);
      if (name) { const words = document.createElement("span"); words.className = "name"; words.textContent = name; el.append(words); }
      el.addEventListener("click", (e) => { e.stopPropagation(); tap(); });
      marks.current.push(new Marker({ element: el, anchor: name ? "bottom" : "center" }).setLngLat([lon, lat]).addTo(m));
    };
    if (p.layers.access) for (const f of p.features.features) {
      const q = f.properties!, k = KINDS[q.kind];
      if (f.geometry.type !== "Point") continue;
      const on = p.picked && "feature" in p.picked && p.picked.feature === q.id;
      put(f.geometry.coordinates[0], f.geometry.coordinates[1], `gg-mark ${k.shape}${on ? " on" : ""}`, k.mark, `${k.name}, ${q.hospital_name}, not verified`, k.colour, () => now.current.onPick({ feature: q.id }));
    }
    for (const h of p.hospitals) {
      const on = p.picked && "hospital" in p.picked && p.picked.hospital === h.hospital_id;
      put(h.campus.lon, h.campus.lat, `gg-home${on ? " on" : ""}`, homeMark(h.hospital_id, p.from, p.to), `Hospital campus: ${h.name}`, homeColour(h.hospital_id, p.from, p.to), () => now.current.onPick({ hospital: h.hospital_id }), h.name);
    }
  }, [ready, p.features, p.hospitals, p.layers, p.from, p.to, p.picked]);

  useEffect(() => {
    const m = map.current;
    if (!m || !ready) return;
    const lines: FeatureCollection = { type: "FeatureCollection", features: (p.route?.routes ?? []).map((r, n) => ({ type: "Feature", properties: { n: Math.min(n, 1) }, geometry: r.geometry })) };
    (m.getSource("route") as GeoJSONSource).setData(lines);
    if (lines.features.length) { const [w, s, e, n] = bboxOf(lines); m.fitBounds([[w, s], [e, n]], { padding: 60, animate: false }); }
  }, [ready, p.route]);

  useEffect(() => {
    const m = map.current, at = p.picked && "hospital" in p.picked ? p.hospitals.find((h) => h.hospital_id === (p.picked as any).hospital) : null;
    if (m && ready && at) m.easeTo({ center: [at.campus.lon, at.campus.lat], zoom: Math.max(m.getZoom(), 15.8), duration: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500 });
  }, [ready, p.picked]);

  return <>{failed && <p className="map-note error" role="alert">The flat map cannot be drawn on this device.</p>}
    <div ref={box} className="map" role="region" aria-label="2D map of Gurugram" data-ready={ready} /></>;
}
