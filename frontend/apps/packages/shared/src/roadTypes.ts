import type { LatLon } from './backend';

/** A mapped gate. `mark`: what an operator said about it, null when nobody has. */
export interface MapGate { id: string; label: string; road: string; lat: number; lon: number; restricted: boolean; tagged_locked: boolean; mark?: 'open' | 'locked' | null }
/** A gate as the operator sees it, with everything that was decided about it. */
export interface GateRow extends MapGate {
  version: number;
  /** An active guided trip will pass it. */
  on_route: boolean;
  alert: { at: string; trips: number } | null;
  audit: { at: string; actor: string; role: string; action: string; reason: string }[];
}
export interface GateMark { state: 'open' | 'locked'; reason: string; expected_version: number }

/** An ambulance with a job, for the people who watch the roads. It says nothing about the patient. */
export interface MovingAmbulance {
  ambulance: string;
  to: string;
  place: string;
  position: { lat: number; lon: number; at?: string; age_s: number; stale: boolean } | null;
  eta: { minutes: number; minutes_low: number; minutes_high: number; distance_m: number } | null;
  coords: LatLon[];
  /** Road reports that lie on its way. */
  reports: string[];
}
/** A guided practice trip. Only the demonstration server has them. */
export interface GuidedTrip { id: string; driver: string; position: { lat: number; lon: number } | null; coords: LatLon[]; routed: boolean; age_s: number | null; gps_ok: boolean }

/** What the report reader made of a text. A person checks and sends it; it never sends anything itself. */
export interface ReadReport {
  fields: { type: string; passability: string; direction: string; note: string };
  road: ReadPlace;
  place: ReadPlace;
  nearby: PlaceChoice[];
}
/** `one`: found. `ask`: several fit, or none does, and a person must choose. `unknown`: the text names none. */
export interface ReadPlace { words: string; state: 'unknown' | 'one' | 'ask'; choices: PlaceChoice[] }
export interface PlaceChoice { name: string; lat: number; lon: number; metres: number }
export interface ReaderStatus { state: 'ready' | 'loading' | 'off'; name?: string }
