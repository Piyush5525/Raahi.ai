import type { AheadPart } from './ahead';
import type { Geo, Incident, LngLat, RoadStatus } from '@raahi/shared';
export type Move = 'in' | 'out' | 'turn' | 'home' | 'north';
/** An ambulance trip on the map. */
export interface CityTrip { id: string; line: LngLat[]; at: LngLat | null; to: LngLat; label: string; on: boolean; urgent: boolean;
  /** Without it, the whole way is drawn as not known. */
  traffic?: AheadPart[];
  /** The last known place is old: the vehicle may be somewhere else by now. */
  old?: boolean;
  /** Where it is heading, in degrees from north, when there is no line to follow. */ heading?: number;
  /** It drives against the direction of its line. */ wrongWay?: boolean;
  /** The road behind it is drawn by the page. */ behind?: boolean;
  /** Two short lines for the sign beside the vehicle. */
  big?: string; small?: string }
/** Mapbox and the built-in models follow this, so the screens do not care which one is showing. */
export interface CityEngine { setTrips?(trips: CityTrip[], onPick: (id: string) => void): void; setData(incidents: Incident[], selected: string): void; setNight(night: boolean): void; setView(v: '3d' | 'top'): void; focus(p: LngLat): void; move(m: Move): void; destroy(): void }

/** `done`: the part of a route that is behind the vehicle. `road`: a stretch of road in the colour of its simulated traffic. */
export type Tone = 'main' | 'other' | 'closed' | 'slow' | 'mark' | 'seg' | 'done' | 'road';
export interface Spot { id: string; name: string; at: LngLat; tone: 'plain' | 'on' | 'from' | 'to' }
/** `seg`: a stretch of the chosen way in the colour of its traffic (`color`), drawn on top of it. */
export interface Line { id: string; line: LngLat[]; tone: Tone; color?: string; /** Dashed: a way that is blocked or uncertain. */ dash?: boolean;
  /** Written beside the way, for example its minutes. */ tag?: string;
  /** Of the chosen way: how the traffic moves along it. */ traffic?: AheadPart[];
  /** Simulated traffic only: how full the road is. */ jam?: TrafficLevel }
/** What a map needs to know of a road report. */
export type Mark = Pick<Incident, 'id' | 'path' | 'status' | 'road' | 'needsReview'> & { /** Written on its sign. */ text?: string; /** Vehicles have met there. */ crash?: boolean };
export interface TrafficState { state: 'loading' | 'shown' | 'nothing' | 'failed'; at: number }
export type TrafficLevel = 'low' | 'moderate' | 'heavy' | 'severe' | 'closed' | 'none';
export type MapKind = 'city' | 'mapbox' | 'google' | 'osm' | 'cesium';
export const MAP_NAME: Record<MapKind, string> = { city: '3D city', google: 'Google Maps', mapbox: 'Mapbox', osm: 'OpenStreetMap', cesium: 'Cesium 3D' };
/** Which maps have live traffic of their own. The other two show none, and never that of another provider. */
export const HAS_TRAFFIC: Record<MapKind, boolean> = { city: false, google: true, mapbox: true, osm: false, cesium: false };
export type Layer = 'traffic' | 'hospitals' | 'ambulances' | 'incidents' | 'routes';
export type Layers = Record<Layer, boolean>;
export interface Camera { center: LngLat; zoom: number }
/** The scene without what the person has switched off. */
export function shown(s: Scene, l: Layers): Scene {
  return { ...s, traffic: l.traffic, hospitals: l.hospitals ? s.hospitals : s.hospitals.filter(h => h.tone === 'from' || h.tone === 'to'), features: l.hospitals ? s.features : null, incidents: l.incidents ? s.incidents : [],
    lines: l.routes ? s.lines : s.lines.filter(x => x.tone === 'closed' && l.incidents), trips: l.ambulances ? (l.routes ? s.trips : s.trips.map(t => ({ ...t, line: [] }))) : [], car: l.ambulances ? s.car : null };
}
/** How many pixels of the map are covered at each side, measured on the screen, with room for the name of a hospital at the edge. */
export function covered(): { left: number; right: number; top: number; bottom: number } {
  const box = (q: string) => { const r = document.querySelector(q)?.getBoundingClientRect(); return r && r.width > 0 && r.height > 0 ? r : null; }, m = box('.stagebox') ?? { left: 0, right: innerWidth, top: 0, bottom: innerHeight, width: innerWidth, height: innerHeight };
  const out = { left: 40, right: 40, top: Math.max(box('.head')?.bottom ?? 0, 0) + 34, bottom: 56 }, zoom = box('.zoom'), dock = box('.nexthour') ?? box('.dock'), key = box('.mapkey');
  if (innerWidth >= 900) {
    const l = box('.col.left > .card') ?? box('.side.left'), r = box('.col.right > .card') ?? box('.side.right'), note = box('.turnbar') ?? box('.simonly'), line = box('.simline'); if (l) out.left = l.right + 60; if (r && r.width > 0) out.right = innerWidth - r.left + 60;
    if (zoom) out.right = Math.max(out.right, innerWidth - zoom.left + 48); if (note) out.top = note.bottom + 40; if (dock) out.bottom = innerHeight - dock.top + 50; if (key) out.bottom = Math.max(out.bottom, innerHeight - key.top + 34); if (line) out.bottom = Math.max(out.bottom, innerHeight - line.top + 34);
  } else { const sim = box('.turnbar') ?? box('.simonly'); if (sim) out.top = Math.max(out.top, sim.bottom + 26); const s = box('.cols') ?? dock; if (s && s.left < m.right - 4 && s.right > m.left + 4) out.bottom = Math.max(0, m.bottom - s.top) + (box('.turnbar') ? 26 : 48); if (zoom) out.right = Math.max(40, m.right - zoom.left + 22); }
  // a sheet that is pulled up leaves almost nothing: the map keeps at least a third for its subject
  if (out.top + out.bottom > m.height * 0.72) { out.top = Math.min(out.top, m.height * 0.36); out.bottom = Math.max(30, m.height * 0.72 - out.top); } if (out.left + out.right > m.width * 0.8) { out.left = 24; out.right = Math.min(out.right, 64); }
  return out;
}
/** Everything one page wants to see on the map. */
export interface Scene {
  hospitals: Spot[]; features: Geo | null; incidents: Mark[]; selected: string; trips: CityTrip[]; lines: Line[];
  /** The vehicle of the simulation or of the driver. `lost`: only its last known place is known. */
  car: { at: LngLat; lost: boolean; /** Where it is heading, in degrees from north: a followed map turns with it. */ heading?: number; /** Two short lines for its sign. */ big?: string; small?: string } | null;
  /** The road the vehicle has driven already. */
  behind?: LngLat[] | null;
  /** Keep the camera on the vehicle. */
  follow: boolean; traffic: boolean; pin: LngLat | null;
  onPick(kind: 'hospital' | 'incident' | 'trip', id: string): void; onPlace(p: LngLat): void; /** A click on one of the `lines`, by its id. Without it, the click means the place. */ onLine?(id: string): void; onTraffic(s: TrafficState): void;
}
const nothing = () => {};
export const EMPTY: Scene = { hospitals: [], features: null, incidents: [], selected: '', trips: [], lines: [], car: null, follow: false, traffic: false, pin: null, onPick: nothing, onPlace: nothing, onTraffic: nothing };
export interface MapEngine {
  setScene(s: Scene): void; setNight(night: boolean): void; setView(v: '3d' | 'top'): void; focus(p: LngLat, zoom?: number): void; fit(points: LngLat[]): void; move(m: Move): void; destroy(): void; camera(): Camera; look(c: Camera): void;
  /** Rides behind one ambulance. null lets go. */
  follow?(id: string | null): void;
  /** Which part of the main-road length in view has a traffic colour. Null when it cannot be measured, for example from too far away. */
  coverage?(roads: LngLat[][]): Coverage | null;
}
/** Kilometres of main road in view, and how many of them have a colour. It says nothing about whether the colours are right. */
export interface Coverage { km: number; knownKm: number }

export const STATUS_COLOR: Record<RoadStatus, string> = { open: '#1c9a69', partial: '#ee9b1d', closed: '#d93636', uncertain: '#2f6bb0' };
export const LINE_COLOR: Record<Tone, string> = { main: '#4f55e0', other: '#8e95bd', closed: '#a01c2c', slow: '#ef7d1a', mark: '#2f6bb0', seg: '#4f55e0', done: '#b3b8d6', road: '#9aa0c4' };
export const TRAFFIC_COLOR: Record<TrafficLevel, string> = { low: '#22a45d', moderate: '#f2c31b', heavy: '#f07f1c', severe: '#d62828', closed: '#1d2147', none: '#9aa0c4' };
export const HOME: { center: LngLat; zoom: number } = { center: [77.0635, 28.4465], zoom: 12.4 };
/** Where the chosen trip ends, unless a hospital mark already stands there. */
export const goalOf = (s: Scene): LngLat | null => { const t = s.trips.find(x => x.on); return !t || s.hospitals.some(h => h.tone === 'to') || (t.at && t.at[0] === t.to[0] && t.at[1] === t.to[1]) ? null : t.to; };
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const FEATURE_NAME: Record<string, string> = { hospital_site: 'Hospital site', possible_enclosure: 'Possible surrounding area', hospital_building: 'Hospital building', candidate_entry_gate: 'Possible entry gate', candidate_exit_gate: 'Possible exit gate', nearby_gate: 'Nearby gate', emergency_ward_entrance: 'Emergency ward door, on foot', service_road_junction: 'Service road junction', driveway_endpoint: 'End of a driveway' };
