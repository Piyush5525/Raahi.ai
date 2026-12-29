/** One set of definitions for the phone and the dashboard, so both agree after every update. */
export type LngLat = [lng: number, lat: number];

/** Road access. Congestion is separate: a road can be open and still slow. */
export type RoadStatus = 'open' | 'partial' | 'closed' | 'uncertain';
export const ROAD_STATUSES: RoadStatus[] = ['open', 'partial', 'closed', 'uncertain'];
export const STATUS_LABEL: Record<RoadStatus, string> = { open: 'Open', partial: 'Partial', closed: 'Closed', uncertain: 'Uncertain' };

export type IncidentCategory = 'crash' | 'congestion' | 'signal' | 'blockage' | 'breakdown' | 'other';
export const CATEGORY_LABEL: Record<IncidentCategory, string> = { crash: 'Crash', congestion: 'Congestion', signal: 'Signal', blockage: 'Blockage', breakdown: 'Breakdown', other: 'Other problem' };
export type VehicleClass = 'all' | 'car' | 'two_wheeler' | 'heavy';
export const VEHICLE_LABEL: Record<VehicleClass, string> = { all: 'All vehicles', car: 'Cars', two_wheeler: 'Two-wheelers', heavy: 'Heavy vehicles' };

/** Where a road report stands: what was only reported, what somebody checked, and what was decided. A report alone is never "open", "partly blocked" or "closed". */
export type ReportStage = 'unverified' | 'disagree' | 'uncertain' | 'open' | 'partial' | 'closed' | 'reopened' | 'over';
export const STAGE_LABEL: Record<ReportStage, string> = { unverified: 'Unverified report', disagree: 'Reports disagree', uncertain: 'Checked: still uncertain', open: 'Verified: road open', partial: 'Verified: partly blocked', closed: 'Verified: closed', reopened: 'Reopened', over: 'No longer active' };
/** `typed`: what the person wrote, when AI filled in the report from it. */
export interface Evidence { at: string; source: string; text: string; typed?: string }
export interface Decision { at: string; reviewer: string; text: string }

export interface Incident {
  id: string;
  category: IncidentCategory;
  /** One direction of travel on one road. */
  edgeId: string;
  road: string;
  junction: string;
  direction: string;
  towards: string;
  from: LngLat;
  to: LngLat;
  /** The affected stretch along the real road, in the direction of travel. */
  path: LngLat[];
  status: RoadStatus;
  needsReview: boolean;
  stage?: ReportStage;
  /** How soon an operator should look at it, worked out by the server, with its reasons. */
  priority?: { level: string; reasons: string[] };
  delayMinutes: number;
  blockedLanes: boolean[];
  vehicleClass: VehicleClass;
  /** Goes up by one on every published decision. */
  version: number;
  cctv: 'live' | 'offline' | 'none';
  evidence: Evidence[];
  decisions: Decision[];
  /** The roads near the reports, each with the directions it runs in. To close a road, one of these must be chosen. */
  choices?: { road: string; ways: { key: string; label: string; path: LngLat[] }[] }[];
  /** The road and direction of the standing decision. */
  chosen?: { road: string; way: string } | null;
  conflict?: boolean;
}

export interface StatusDecision {
  status: RoadStatus;
  vehicleClass: VehicleClass;
  blockedLanes: boolean[];
  reason: string;
  /** The version the reviewer was looking at. The backend rejects the update if it is out of date. */
  expectedVersion: number;
  /** Which road and direction, from Incident.choices. The server needs them for closed and partial. */
  road?: string;
  way?: string;
  /** Required to reopen a closed road. */
  freshConfirmation?: boolean;
}

export type SignalMode = 'fixed' | 'adaptive' | 'manual' | 'outage' | 'unknown';
export const SIGNAL_LABEL: Record<SignalMode, string> = { fixed: 'Fixed timing', adaptive: 'Adaptive', manual: 'Manual control', outage: 'Confirmed outage', unknown: 'Unknown' };
export interface Signal { id: string; junction: string; position: LngLat; mode: SignalMode; feedLive: boolean; checkedAt: string; confirmedBy?: string }

export type Maneuver = 'straight' | 'left' | 'right' | 'arrive';
export interface RouteStep { maneuver: Maneuver; road: string; place: string; /** Distance from the start of the route. */ atKm: number }
export interface Restriction { incidentId: string; status: RoadStatus; junction: string; direction: string; delayMinutes: number }
export interface Route { id: string; via: string; geometry: LngLat[]; steps: RouteStep[]; distanceKm: number; etaMinutes: number; restrictions: Restriction[] }

export interface Place { id: string; name: string; detail: string; position: LngLat; inCoverage: boolean }

export interface Trip {
  id: string;
  destination: Place;
  /** Goes up by one every time the active route changes. */
  routeVersion: number;
  activeRouteId: string;
  routes: Route[];
  /** False when every legal route is closed or leaves Gurugram. */
  routeAvailable: boolean;
}

export interface GpsFix { position: LngLat; accuracyM: number; timestamp: string; speedKmh?: number; heading?: number }

/** Sent over WS /trips/{id}/events. */
export interface TripEvent {
  type: 'warning' | 'reroute' | 'clearance';
  tripId: string;
  incidentId: string;
  incidentVersion: number;
  routeVersion: number;
  timestamp: string;
  spokenMessage: string;
  status: RoadStatus;
  title: string;
  detail: string;
  /** The affected stretch, in the direction of travel, so the phone can draw it. */
  segment?: LngLat[];
  /** An optional faster route. The driver chooses. */
  offer?: { routeId: string; savesMinutes: number };
  /** Heading for the alert, such as "Heavy traffic" or "Junction delay". Defaults to the road status. */
  label?: string;
  /** Updated time to arrival on the current route, including queues. */
  minutesLeft?: number;
  /** Set when a closure leaves no legal route. */
  noRoute?: boolean;
}

export type ReportKind = 'accident' | 'blocked' | 'slow_traffic' | 'signal_problem' | 'unsure';
export const REPORT_LABEL: Record<ReportKind, string> = { accident: 'Accident', blocked: 'Road blocked', slow_traffic: 'Slow traffic', signal_problem: 'Signal problem', unsure: 'Unsure' };
export type Passability = 'all_moving' | 'some_blocked' | 'none_passing' | 'unsure';
export const PASS_LABEL: Record<Passability, string> = { all_moving: 'All lanes moving', some_blocked: 'Some lanes blocked', none_passing: 'Nothing getting past', unsure: 'Unsure' };
export interface Report { requestId: string; position: LngLat; edgeId?: string; towards?: string; kind: ReportKind; passability: Passability; observedAt: string }
export interface ReportReceipt { incidentId: string; merged: boolean }

/** `role` says which kind of screens; `account` is the exact role on the server, which decides what is allowed. */
export interface Session { token: string; name: string; role: 'driver' | 'reviewer' | 'hospital' | 'dispatcher' | 'authority'; account?: 'sending_hospital' | 'receiving_hospital' | 'ambulance_service' | 'driver' | 'operator' | 'authority' }
