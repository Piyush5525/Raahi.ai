import type { Geo, Incident, LngLat, RoadStatus } from '@raahi/shared';
export type Move = 'in' | 'out' | 'turn' | 'home';
/** An ambulance trip on the map. */
export interface CityTrip { id: string; line: LngLat[]; at: LngLat | null; to: LngLat; label: string; on: boolean; urgent: boolean }
/** Mapbox and the built-in models follow this, so the screens do not care which one is showing. */
export interface CityEngine { setTrips?(trips: CityTrip[], onPick: (id: string) => void): void; setData(incidents: Incident[], selected: string): void; setNight(night: boolean): void; setView(v: '3d' | 'top'): void; focus(p: LngLat): void; move(m: Move): void; destroy(): void }

export type Tone = 'main' | 'other' | 'closed' | 'slow' | 'mark';
export interface Spot { id: string; name: string; at: LngLat; tone: 'plain' | 'on' | 'from' | 'to' }
export interface Line { id: string; line: LngLat[]; tone: Tone }
export interface TrafficState { state: 'loading' | 'shown' | 'nothing' | 'failed'; at: number }
export type TrafficLevel = 'low' | 'moderate' | 'heavy' | 'severe' | 'closed' | 'none';
/** Everything one page wants to see on the map. */
export interface Scene {
  hospitals: Spot[]; features: Geo | null; incidents: Incident[]; selected: string; trips: CityTrip[]; lines: Line[];
  /** The vehicle of the simulation or of the driver. `lost`: only its last known place is known. */
  car: { at: LngLat; lost: boolean } | null;
  /** Keep the camera on the vehicle. */
  follow: boolean; traffic: boolean; pin: LngLat | null;
  onPick(kind: 'hospital' | 'incident' | 'trip', id: string): void; onPlace(p: LngLat): void; onTraffic(s: TrafficState): void;
}
const nothing = () => {};
export const EMPTY: Scene = { hospitals: [], features: null, incidents: [], selected: '', trips: [], lines: [], car: null, follow: false, traffic: false, pin: null, onPick: nothing, onPlace: nothing, onTraffic: nothing };
export interface MapEngine {
  setScene(s: Scene): void; setNight(night: boolean): void; setView(v: '3d' | 'top'): void; focus(p: LngLat, zoom?: number): void; fit(points: LngLat[]): void; move(m: Move): void; destroy(): void;
  /** How much of the main roads in view the traffic provider knows something about. */
  coverage?(roads: LngLat[][]): Coverage;
}
export interface Coverage { checked: number; known: number; levels: Record<TrafficLevel, number> }

export const STATUS_COLOR: Record<RoadStatus, string> = { open: '#1c9a69', partial: '#ee9b1d', closed: '#d93636', uncertain: '#3d7cc4' };
export const LINE_COLOR: Record<Tone, string> = { main: '#4f55e0', other: '#8e95bd', closed: '#a01c2c', slow: '#ef7d1a', mark: '#3d7cc4' };
export const TRAFFIC_COLOR: Record<TrafficLevel, string> = { low: '#22a45d', moderate: '#f2c31b', heavy: '#f07f1c', severe: '#d62828', closed: '#1d2147', none: '#9aa0c4' };
export const HOME: { center: LngLat; zoom: number } = { center: [77.0635, 28.4465], zoom: 12.4 };
/** Where the chosen trip ends, unless a hospital mark already stands there. */
export const goalOf = (s: Scene): LngLat | null => { const t = s.trips.find(x => x.on); return !t || s.hospitals.some(h => h.tone === 'to') || (t.at && t.at[0] === t.to[0] && t.at[1] === t.to[1]) ? null : t.to; };
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const FEATURE_NAME: Record<string, string> = { hospital_site: 'Hospital site', possible_enclosure: 'Possible surrounding area', hospital_building: 'Hospital building', candidate_entry_gate: 'Possible entry gate', candidate_exit_gate: 'Possible exit gate', nearby_gate: 'Nearby gate', emergency_ward_entrance: 'Emergency ward door, on foot', service_road_junction: 'Service road junction', driveway_endpoint: 'End of a driveway' };
