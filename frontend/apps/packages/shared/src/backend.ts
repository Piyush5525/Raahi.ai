import { ApiError, ConflictError } from './api';
import type * as Raw from './backendTypes';
import type { TransferTraffic } from './care';
import type { GateMark, GateRow, GuidedTrip, MapGate, MovingAmbulance, ReadReport, ReaderStatus } from './roadTypes';

/** The real addresses of the RAAHI server (backend/src). Every screen and both adapters (httpApi, httpCare) go through here. */
export type Role = Raw.LoginOut['role'];
export type CaseStatus = Raw.CaseOut['status'];
export type CareNeed = Raw.ReferralIn['needs'][number];
export type CheckState = Raw.ChecklistIn['status'];
export type StepName = Raw.StepIn['step'];
export const ROLE_LABEL: Record<Role, string> = { sending_hospital: 'Sending hospital', receiving_hospital: 'Receiving hospital', ambulance_service: 'Ambulance service', driver: 'Ambulance driver', operator: 'Traffic operator', authority: 'Traffic authority' };
/** [lat, lon], as the server writes places. Mapbox wants [lng, lat]: use toLine. */
export type LatLon = [number, number];
export const toLine = (points: LatLon[]): [number, number][] => points.map(([lat, lon]) => [lon, lat]);

export interface Section { from: string | null; to: string | null; length_m: number; two_way: boolean; trips: number }
export interface Way extends Section { key: string; towards: string | null; segments: Segment[] }
export interface Segment { road: string; level: string; heading: string; coords: LatLon[] }
export interface RoadReport { report_id: string; source_type: string; source_id: string; observed_at: string; passability: string; direction: string; note: string | null; ai_text?: string | null; age_s: number }
export interface RoadIncident {
  id: string; version: number; status: string; road_state: 'closed' | 'partial' | 'warning' | 'clear'; type: string; priority: string; priority_reasons: string[]; sources: number;
  direction: string; lat: number; lon: number; road: string; chosen: { road: string; direction: string } | null; conflict: boolean; age_s: number; evidence_requested: boolean; decision: string | null;
  segments?: Segment[]; choices?: { road: string; directions: Way[] }[]; reports?: RoadReport[]; audit?: { at: string; actor: string; role: string; action: string; reason: string }[]; section?: Section | null;
}
export interface RoadDecision { action: 'request_evidence' | 'open' | 'partial' | 'close' | 'uncertain' | 'reopen'; reason: string; expected_version: number; road?: string; direction?: string }
export interface NewReport { lat: number; lon: number; type: string; passability: string; direction?: string; road_id?: string; note?: string; report_id?: string; observed_at?: string; stopped_or_passenger?: boolean; /** The text that the form was filled from by the report reader. */ ai_text?: string }

export interface TripRoute { version: number; coords: LatLon[]; metres: number; eta_s: number; eta_low_s: number; eta_high_s: number; turns: { in_m: number; action: string; road: string }[]; label: string }
export interface TripAlert { id: string; kind: string; version?: number; road?: string; type?: string; confirmed?: boolean; cause?: string; keep_old?: boolean; wrong_way?: boolean; withdrawn?: boolean; assumed_delay_s?: number | null; locked_gate?: boolean; kept?: boolean; last_known?: boolean; old_s?: number; new_s?: number; delta_s?: number | null }
export interface TripView {
  id: string; status: string; position: { lat: number; lon: number } | LatLon | null; route: TripRoute | null; message: string; gps_ok: boolean; arrived: boolean;
  offer: { id: number; saving_s: number; eta_s: number; coords: LatLon[]; cause?: string; old_s?: number; new_s?: number; gates?: MapGate[] } | null; alerts: TripAlert[]; next_turn: { in_m: number; action: string; road: string } | null; closed: LatLon[][]; revision: number; gates?: MapGate[]; position_age_s?: number | null;
}

export interface HospitalPlace {
  hospital_id: string; name: string; address: string; campus: { lat: number; lon: number; note: string | null }; contact_phone: string | null; emergency_phone: string | null; published_service: string | null;
  bed_availability: string; transfer_acceptance: string; ambulance_routing: string; reviewed_on: string | null; access: Record<string, Access | null>;
}
/** One turn: metres from the start of the way. `turn`: left, right, slight left, uturn, continue, or roundabout:side:exit. `text`: the provider's own words. */
export interface TurnStep { m: number; turn: string; road: string; text?: string }
/** One way as Google or Mapbox gives it, judged by our server. `path` is [lat, lon]. */
export interface PlanWay {
  id: number; shortest: boolean; by: string[]; metres: number; seconds: number; calm_seconds: number | null; delay_s: number | null; path: LatLon[]; warnings: string[]; steps?: TurnStep[];
  traffic: { from: number; to: number; level: TrafficWord }[]; unknown_share: number | null; jam_share: number | null; limits_known_share?: number | null;
  incidents: { id: string; source: string; category: string; severity: string | null; closed: boolean; description: string; geometry: LatLon[]; created_at: string | null; verified_by_us: false }[];
  blocked_by: string[]; blocked_sure: boolean; doubtful: string[];
  /** Congestion detail by length of the route. The two numbers add up to 100. Null: it cannot be measured. It says nothing about the travel time. */
  coverage: { known_pct: number; unknown_pct: number; of: string } | null;
}
export type TrafficWord = 'low' | 'moderate' | 'heavy' | 'severe' | 'closed' | 'unknown';
export interface PlanAdvice { kind: 'unavailable' | 'changed' | 'blocked' | 'no_route' | 'faster' | 'keep' | 'verify' | 'warn' | 'no_traffic'; text: string; route?: number }
export interface Plan {
  provider: 'google' | 'mapbox'; provider_name: string; state: string; why: string; origin: string; destination: string; mark: string; calculated_at: string; operational: false; label: string;
  routes: PlanWay[]; current: number | null; advice: PlanAdvice[]; obstructions: Obstruction[]; time_kind: string; calm_kind: string; observed_at: null; observed_why: string;
}
export interface Obstruction { kind: 'closed' | 'partial' | 'warning'; road: string; line: LatLon[]; why: string; sure: boolean }
export interface StatusReport { id: string; type: string; status: string; road_state: string; lat: number; lon: number; road: string; direction: string; age_s: number; decided_by: 'operator' | 'authority' | null }
/** `mark` changes when a road is closed, limited or opened again: then a shown way should be asked for once more. */
export interface RoadStatusNow { mark: string; obstructions: Obstruction[]; reports: StatusReport[]; as_of: string }
export interface MapplsTimes {
  calm: { metres: number; seconds: number } | null; calm_state: string; calm_why: string; traffic: { metres: number; seconds: number } | null; traffic_state: string; traffic_why: string;
  comparable: boolean; delay_s: number | null; asked_at: string; note: string | null;
}
export interface CityTiles { ready: boolean; made?: string; counts?: Record<string, number>; heights_known?: number; places?: Record<string, number> }
export interface MapConfig { centre: { lat: number; lon: number }; cesium_token: string | null; google_maps_key: string | null; google_map_id: string | null; /** Only when the owner approved Mapbox. */ mapbox_token: string | null; /** Services that may not be used now, each with the reason. */ off: Partial<Record<'google' | 'mapbox' | 'cesium' | 'mappls', string>>; mode: 'live' | 'demo' }
export type FigureGroup = 'fleet' | 'transfers' | 'hospitals' | 'traffic' | 'incidents' | 'gps';
export interface Figure { id: string; group: FigureGroup; label: string; value: number | null; kind: 'live' | 'historical' | 'static'; source: string; why: string | null; as_of: string }
export interface Overview { figures: Figure[]; recent: { at: string; by: string; action: string; case: string | null }[]; hidden: string }
export interface SystemPart { id: string; label: string; state: 'good' | 'caution' | 'bad' | 'unknown'; text: string; at: string | null }
export interface JourneyRow {
  id: string; state: 'started' | 'finished' | 'abandoned'; started_at: string; ended_at: string | null; elapsed_s: number | null; etas: Partial<Record<string, number>>; abs_error_s: number | null; error_pct: number | null; fixes: number | null;
  accuracy_mean_m: number | null; accuracy_worst_m: number | null; gaps: number | null; gap_longest_s: number | null; gps_share: number | null; deviation_max_m: number | null; reached: boolean; valid: boolean; why_not: string | null;
}
export interface JourneyStart { journey: JourneyRow; path: LatLon[]; goal: LatLon; near_m: number; gap_s: number; other: { provider: string; name: string; seconds: number | null; why: string; stored: false } | null }
export interface JourneyEnd { finished: boolean; reached: boolean; elapsed_s: number; fixes: number; accuracy_mean_m: number | null; accuracy_worst_m: number | null; gaps: number; gap_longest_s: number; gap_total_s: number; deviation_max_m: number | null }
export interface JourneyReport {
  mine: JourneyRow[]; running: string | null; all: number; needed: number; closest: string | null; why: string | null;
  providers: { provider: string; name: string; valid: number; enough: boolean; mean_abs_s: number | null; median_abs_s: number | null; mean_pct: number | null; why: string | null }[];
}
export interface Provider {
  id: string; name: string; use: string; traffic: string; limits: string; attribution: string; configured: boolean; state: string; last: { state: string; why: string; at: string } | null; used_today: number | null; per_day: number | null; can_check: boolean;
}
export interface IncidentSource { id: string; name: string; state: string; kind: 'own' | 'third_party' | 'official'; why: string }
export interface Tracking { state: 'live' | 'stale' | 'off' | 'never'; age_s: number | null; accuracy_m: number | null; connected: boolean }
export interface DriverRow { driver: string; ambulance: string | null; lat: number | null; lon: number | null; tracking: Tracking }
export interface AmbulanceIn { plate: string; type: 'basic' | 'advanced'; equipment: string[]; driver: string; call_name?: string }
export interface DutyFix { lat: number; lon: number; age_s: number; accuracy_m: number | null; speed_kmh: number | null; heading: number | null }
export interface Duty { sharing: boolean; since: string | null; last: (DutyFix & { at: string }) | null; tracking: Tracking; stale_after_s: number }
export interface Capacity { hospital: string; told: { can: Partial<Record<string, number>>; at: string; by: string } | null; state: 'never told' | 'too old' | 'current'; valid_hours: number; needs: { id: string; label: { en: string; hi: string } }[] }
export interface Boundary { hospital_id: string; status: 'verified' | 'rejected' | 'unverified'; from_feature: number; verification_source: string | null; verified_on: string | null; notes: string | null; version: number }
export interface BoundaryIn { status: 'verified' | 'rejected'; from_feature: number; source: string; verified_on: string; notes?: string; version: number }
export interface Access { status: 'unverified' | 'verified' | 'rejected'; lat: number | null; lon: number | null; label: string | null; verified_on: string | null; verification_source: string | null; notes: string | null; restrictions?: string | null; emergency_access?: boolean | null; verified_by?: string | null; version: number }
export interface AccessIn { status: Access['status']; restrictions?: string; emergency_access?: boolean; lat?: number; lon?: number; label?: string; source?: string; verified_on?: string; notes?: string; from_feature?: number; version: number }
export interface Geo { type: 'FeatureCollection'; features: { type: 'Feature'; properties: Record<string, unknown>; geometry: { type: string; coordinates: unknown } }[] }

export interface RouteWay { steps?: TurnStep[]; id: number; coords: LatLon[]; metres: number; eta_s: number; eta_low_s: number; eta_high_s: number; by: string[]; gates: number; warnings: string[]; /** The one the engine recommends. The list is in order of time. */ chosen?: boolean }
export interface Advice { kind: 'closure_avoided' | 'no_route' | 'verify' | 'warn' | 'reroute' | 'faster' | 'keep'; text: string; confirm?: boolean; saving_s?: number }
export interface Comparison { mode: 'route_preview'; origin: string; destination: string; routes: RouteWay[]; advice: Advice[]; closed: LatLon[][]; speeds: string; label: string; traffic_included: false }
export type SimKind = 'accident' | 'accident_closed' | 'unverified' | 'congestion' | 'works' | 'partial' | 'closed';
export type SimLevel = 'free' | 'moderate' | 'heavy' | 'severe';
/** level: how slow simulated traffic is. both: also the other direction. reach_m: how far along the road, each way. */
export interface SimEvent { id: number; kind: SimKind; edge: number; level?: SimLevel; both?: boolean; reach_m?: number }
/** What the fixed rules of the simulation say, with the numbers behind it. */
export interface SimDecision { choice: 'keep' | 'offer' | 'must' | 'none'; text: string; present_s: number | null; best_s: number | null; saving_s: number | null; needed_s: number }
export interface SimLeg { edge: number; road: string; metres: number; from: number; seconds: number; coords: LatLon[] }
export interface SimWay extends RouteWay { legs: SimLeg[]; /** Simulated seconds more than on empty roads. */ delay_s: number }
export interface SimShown { id: number; kind: SimKind; what: string; edges: number[]; level: SimLevel | null; lines: LatLon[][]; road: string; direction: string }
export interface SimPlan { mode: 'simulation'; simulated: true; routes: SimWay[]; present: { passable: boolean; eta_s: number | null; metres: number; legs: SimLeg[]; delay_s: number; steps?: TurnStep[] } | null; advice: Advice[]; decision: SimDecision | null; events: SimShown[]; label: string }
export interface SimRequest { origin: string; destination: string; events?: SimEvent[]; at?: { edge: number; offset: number; before: number[] }; current?: number[]; /** Simulated seconds since the way was last changed. */ since_change_s?: number }
export interface SimSegment { edge: number; road: string; direction: string; coords: LatLon[]; metres: number }
export interface CaseRoute { case_id: string; coords: LatLon[]; to: string | null; on_road_map?: boolean; estimate: Raw.Estimate | null; /** Null when no road is followed. */ traffic?: TransferTraffic | null; steps?: TurnStep[]; /** Mapped gates on the way that nobody has marked open. */ gates?: MapGate[]; /** The last places of the phone run against a one-way road. */ wrong_way?: boolean }

const enc = encodeURIComponent;
/** What the server says, as one sentence for a person. */
function said(status: number, detail: unknown): string {
  if (typeof detail === 'string') return `${detail[0]?.toUpperCase() ?? ''}${detail.slice(1)}`;
  if (Array.isArray(detail)) return detail.map(d => { const { loc, msg } = d as { loc?: unknown[]; msg?: string }; return `${String(loc?.at(-1) ?? 'A field').replaceAll('_', ' ')}: ${msg ?? 'is not right'}`; }).join('. ');
  if (detail && typeof (detail as { message?: unknown }).message === 'string') return said(status, (detail as { message: string }).message);
  return { 401: 'Sign in again.', 403: 'Your account cannot do this.', 413: 'That is too long to send.', 429: 'Too many tries. Wait a minute.' }[status] ?? 'Something went wrong. Try again.';
}

export class Backend {
  token: string | null = null;
  /** Called once when the server no longer accepts the sign-in. */
  onExpired: () => void = () => {};
  readonly base: string;
  /** base: '' for the address the page came from. */
  constructor(base = '') { this.base = base.replace(/\/$/, ''); }
  setToken(t: string | null) { this.token = t; }

  async call<T>(method: 'GET' | 'POST', path: string, body?: unknown, wait = 20000): Promise<T> {
    const stop = new AbortController(), timer = setTimeout(() => stop.abort(), wait), token = this.token;
    try {
      const res = await fetch(this.base + path, { method, signal: stop.signal, headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? (method === 'POST' ? '' : undefined) : JSON.stringify(body) });
      const data = await res.json().catch(() => null) as { detail?: unknown } | null;
      if (res.ok) return data as T;
      if (res.status === 401 && token && token === this.token) this.onExpired();
      if (res.status === 409) throw Object.assign(new ConflictError(said(409, data?.detail)), { detail: data?.detail });
      throw new ApiError(res.status, said(res.status, data?.detail));
    } finally { clearTimeout(timer); }
  }
  private get<T>(path: string, wait?: number) { return this.call<T>('GET', path, undefined, wait); }
  private post<T>(path: string, body: unknown = {}) { return this.call<T>('POST', path, body); }
  private at(id: string, rest = '') { return `/api/cases/${enc(id)}${rest}`; }

  /* everybody */
  login(username: string, password: string) { return this.post<Raw.LoginOut>('/api/login', { username, password }); }
  me() { return this.get<Raw.MeOut>('/api/me'); }
  options() { return this.get<Raw.OptionsOut>('/api/options'); }

  /* transfers */
  cases(status?: CaseStatus) { return this.get<Raw.CasesOut>(`/api/cases${status ? `?status=${status}` : ''}`).then(r => r.cases); }
  case(id: string) { return this.get<Raw.CaseOut>(this.at(id)); }
  caseRoute(id: string) { return this.get<CaseRoute>(`/v1/cases/${enc(id)}/route`); }
  timeline(id: string) { return this.get<Raw.TimelineOut>(this.at(id, '/timeline')); }
  shortlist(needs: CareNeed[], case_id?: string) { return this.post<Raw.ShortlistOut>('/api/hospitals/shortlist', { needs, ...(case_id ? { case_id } : {}) }); }
  createCase(r: Raw.ReferralIn) { return this.post<Raw.CaseOut>('/api/cases', r); }
  changeHospital(id: string, receiving_hospital: string, reason?: string) { return this.post<Raw.CaseOut>(this.at(id, '/hospital'), { receiving_hospital, ...(reason ? { reason } : {}) }); }
  cancelCase(id: string, reason: string) { return this.post<Raw.CaseOut>(this.at(id, '/cancel'), { reason }); }
  answer(id: string, a: Raw.AnswerIn) { return this.post<Raw.CaseOut>(this.at(id, '/answer'), a); }
  checklist(id: string, item: string, status: CheckState) { return this.post<Raw.CaseOut>(this.at(id, `/checklist/${enc(item)}`), { status }); }
  gate(id: string, gate: string) { return this.post<Raw.CaseOut>(this.at(id, '/gate'), { gate }); }
  received(id: string) { return this.post<Raw.CaseOut>(this.at(id, '/received')); }
  notArrived(id: string, note?: string) { return this.post<Raw.CaseOut>(this.at(id, '/not-arrived'), note ? { note } : {}); }
  fleet() { return this.get<Raw.FleetOut>('/api/ambulances').then(r => r.ambulances); }
  freeAmbulances(id: string) { return this.get<Raw.FreeOut>(this.at(id, '/ambulances')).then(r => r.ambulances); }
  assign(id: string, a: Raw.AssignIn) { return this.post<Raw.CaseOut>(this.at(id, '/assign'), a); }
  helpSeen(id: string) { return this.post<Raw.CaseOut>(this.at(id, '/help/seen')); }
  freeAmbulance(id: string, reason: string) { return this.post<Raw.CaseOut>(this.at(id, '/free-ambulance'), { reason }); }
  step(id: string, step: StepName) { return this.post<Raw.CaseOut>(this.at(id, '/steps'), { step }); }
  equipmentCheck(id: string, items: Raw.EquipmentIn['items']) { return this.post<Raw.CaseOut>(this.at(id, '/equipment-check'), { items }); }
  askHelp(id: string, kind: Raw.HelpIn['kind']) { return this.post<Raw.CaseOut>(this.at(id, '/help'), { kind }); }
  sendPosition(id: string, p: Raw.PositionIn) { return this.post<Raw.PositionOut>(this.at(id, '/position'), p); }
  /** A SIMULATED ambulance drives this case. Only while the server is in demo mode. */
  simulatedDrive(id: string, action: 'start' | 'stop', speed = 10) { return this.post<Raw.SimulateOut>(`/api/demo/cases/${enc(id)}/drive`, { action, speed, auto_steps: false }); }
  /** Average times of finished transfers. Real and simulated ones apart. */
  times() { return this.get<Raw.AveragesOut>('/api/times'); }
  audit(id: string) { return this.get<Raw.AuditOut>(this.at(id, '/audit')).then(r => r.entries); }
  /** Whether the note reader is there. */
  aiStatus() { return this.get<Raw.AiStatus>('/api/ai'); }
  /** The reader fills in what a note says. It never chooses the priority or the hospital. `typed`: fields a person has touched. */
  readNote(text: string, typed: Raw.ReadingIn['typed'] = []) { return this.post<Raw.NoteReading>('/api/referrals/note-readings', { text, typed }); }
  noteReading(id: string, typed: string[] = []) { return this.get<Raw.NoteReading>(`/api/referrals/note-readings/${enc(id)}?${typed.map(t => `typed=${enc(t)}`).join('&')}`); }
  alerts(openOnly = true) { return this.get<Raw.AlertsOut>(`/api/alerts?open_only=${openOnly}`).then(r => r.alerts); }
  alertAction(id: string, action: Raw.AlertIn['action']) { return this.post<Raw.AlertOut>(`/api/alerts/${enc(id)}/action`, { action }); }

  /* roads */
  incidents() { return this.get<{ incidents: RoadIncident[] }>('/incidents?full=true').then(r => r.incidents); }
  decide(id: string, d: RoadDecision) { return this.post<RoadIncident>(`/incidents/${enc(id)}/status`, d); }
  /** The chosen road travels as words for the operator: road_id means one single segment, and the server refuses a name there. */
  report({ road, ...r }: NewReport & { road?: string }) { if (road && road !== 'unnamed road') r.note = `On ${road}.${r.note ? ` ${r.note}` : ''}`.slice(0, 280); return this.post<{ status: string; incident_id?: string; report_id?: string }>('/reports', r); }
  roadsAt(lat: number, lon: number, direction = 'unknown') { return this.get<{ roads: string[] }>(`/reports/roads_at?lat=${lat}&lon=${lon}&direction=${direction}`).then(r => r.roads); }

  reader() { return this.get<ReaderStatus>('/reports/reader'); }
  readReport(text: string, lat: number, lon: number) { return this.call<ReadReport>('POST', '/reports/read', { text, lat, lon }, 40000); }
  /** Gates that need attention, or with words those that match them (at most 50). */
  gates(query = '') { return this.get<{ gates: GateRow[] }>(`/gates?q=${enc(query)}`).then(r => r.gates); }
  markGate(id: string, m: GateMark) { return this.post<GateRow>(`/gates/${enc(id)}/status`, m); }
  movingAmbulances() { return this.get<{ ambulances: MovingAmbulance[]; as_of: string }>('/v1/roads/ambulances').then(r => r.ambulances); }
  guidedTrips() { return this.get<{ trips: GuidedTrip[] }>('/ops/trips').then(r => r.trips); }

  /* a guided trip of a driver */
  startTrip(origin: LatLon, destination: LatLon) { const p = ([lat, lon]: LatLon) => ({ lat, lon }); return this.post<TripView>('/trips', { origin: p(origin), destination: p(destination) }); }
  trip(id: string) { return this.get<TripView>(`/trips/${enc(id)}`); }
  tripLocation(id: string, l: { seq: number; lat?: number; lon?: number; gps_lost?: boolean; heading?: number }) { return this.post<TripView>(`/trips/${enc(id)}/location`, l); }
  endTrip(id: string) { return this.post<TripView>(`/trips/${enc(id)}/end`); }
  detour(id: string, offer_id: number, accept: boolean) { return this.post<TripView>(`/trips/${enc(id)}/detour`, { offer_id, accept }); }
  keepOldRoute(id: string) { return this.post<TripView>(`/trips/${enc(id)}/keep`); }
  /** SIMULATED traffic on a practice trip. */
  practiceTraffic(id: string, level: 'slow' | 'heavy' | 'clear', road?: string) { return this.post<TripView>(`/trips/${enc(id)}/demo-traffic`, { level, ...(road ? { road } : {}) }); }

  /* Gurugram map */
  hospitals() { return this.get<{ hospitals: HospitalPlace[] }>('/v1/hospitals').then(r => r.hospitals); }
  features() { return this.get<Geo>('/v1/hospitals/features'); }
  checkAccess(id: string, kind: string, a: AccessIn) { return this.post<{ access: Access; warnings: string[] }>(`/v1/hospitals/${enc(id)}/access/${enc(kind)}`, a); }
  roads() { return this.get<Geo>('/v1/map/roads', 40000); }
  /** What the server's own detailed map of the city holds. The tiles themselves are at /v1/map/tiles/{z}/{x}/{y}. */
  cityTiles() { return this.get<CityTiles>('/v1/map/city'); }
  /** Whether the separate simulator runs on the server's computer, and how to start it. */
  simulator() { return this.get<{ running: boolean; port: number; command: string }>('/v1/simulator'); }
  /** Starts it on the server's computer. It answers at once: ask `simulator()` until it runs. */
  startSimulator() { return this.post<{ started: boolean; port: number }>('/v1/simulator/start', {}); }
  /** A pass for the simulator, good once and for a minute. */
  simulatorPass() { return this.post<{ ticket: string }>('/v1/simulator/pass', {}); }
  /** On the simulator: the pass instead of a password. */
  enterSimulator(ticket: string) { return this.post<Raw.LoginOut>('/v1/simulator/enter', { ticket }); }
  /** Asked before a map is loaded that its provider counts. Refused when it is switched off or our own daily limit is reached. */
  openMap(kind: 'google' | 'mapbox' | 'cesium') { return this.post<{ today: number; per_day: number }>(`/v1/map/open/${kind}`, {}); }
  /** Named junctions, stations and stops, from OpenStreetMap. */
  places() { return this.get<Geo>('/v1/map/places'); }
  compare(origin: string, destination: string) { return this.get<Comparison>(`/v1/routes/compare?origin=${enc(origin)}&destination=${enc(destination)}`); }
  simulate(r: SimRequest) { return this.post<SimPlan>('/v1/simulation/plan', r); }
  simRoad(lat: number, lon: number) { return this.get<{ segments: SimSegment[] }>(`/v1/simulation/road?lat=${lat}&lon=${lon}`).then(r => r.segments); }

  mapConfig() { return this.get<MapConfig>('/v1/map/config'); }
  /** Ways with traffic, for the map of the same provider only. `current`: the way on the screen, kept unless there is a reason. */
  plan(provider: 'google' | 'mapbox', origin: string, destination: string, current: LatLon[] = []) { return this.post<Plan>('/v1/routes/plan', { provider, origin, destination, current }); }
  roadStatus() { return this.get<RoadStatusNow>('/v1/roads/status'); }
  mappls(origin: string, destination: string) { return this.get<MapplsTimes>(`/v1/routes/mappls?origin=${enc(origin)}&destination=${enc(destination)}`); }
  boundaries() { return this.get<{ boundaries: Boundary[] }>('/v1/hospitals/boundaries').then(r => r.boundaries); }
  checkBoundary(id: string, b: BoundaryIn) { return this.post<{ boundary: Boundary }>(`/v1/hospitals/${enc(id)}/boundary`, b); }
  providers() { return this.get<{ providers: Provider[]; incident_sources: IncidentSource[] }>('/v1/providers'); }
  checkProvider(id: string) { return this.post<Provider>(`/v1/providers/${enc(id)}/check`); }

  /* live operation */
  /** Each part of the system with its own state. */
  system() { return this.get<{ parts: SystemPart[]; as_of: string }>('/v1/system'); }
  /** Test journeys without a patient. */
  journeys() { return this.get<JourneyReport>('/v1/journeys'); }
  startJourney(destination: string, at: { lat: number; lon: number; age_s: number }, also?: 'google' | 'mapbox') { return this.post<JourneyStart>('/v1/journeys', { consent: true, no_patient: true, destination, ...at, ...(also ? { also } : {}) }); }
  endJourney(id: string, r: JourneyEnd) { return this.post<JourneyRow>(`/v1/journeys/${enc(id)}/end`, r); }
  removeJourney(id: string) { return this.post<{ id: string }>(`/v1/journeys/${enc(id)}/remove`); }
  overview() { return this.get<Overview>('/v1/overview'); }
  drivers() { return this.get<{ drivers: DriverRow[] }>('/v1/drivers').then(r => r.drivers); }
  addAmbulance(a: AmbulanceIn) { return this.post<Raw.FleetAmbulance>('/v1/ambulances', a); }
  changeAmbulance(a: AmbulanceIn) { return this.post<Raw.FleetAmbulance>(`/v1/ambulances/${enc(a.plate)}`, a); }
  retireAmbulance(plate: string, reason: string) { return this.post<{ id: string }>(`/v1/ambulances/${enc(plate)}/retire`, { reason }); }
  duty() { return this.get<Duty>('/v1/driver/location'); }
  shareLocation(sharing: boolean, fix?: DutyFix) { return this.post<Duty>('/v1/driver/location', { sharing, ...fix }); }
  capacity() { return this.get<Capacity>('/v1/hospital/capacity'); }
  tellCapacity(can: Record<string, number>) { return this.post<Capacity>('/v1/hospital/capacity', { can }); }

  /**
   * One open line to the server. It opens again by itself, waiting a little longer each time (at most 15 s), and counts
   * as lost when nothing, not even a ping, comes for 20 s. The token goes in the first message, never in the address.
   */
  private line(path: string, first: () => object, onMessage: (m: Record<string, unknown>) => void, onState: (up: boolean) => void): () => void {
    let ws: WebSocket | null = null, tries = 0, over = false, again: ReturnType<typeof setTimeout> | undefined, quiet: ReturnType<typeof setTimeout> | undefined;
    const origin = this.base || (globalThis as unknown as { location?: { origin: string } }).location?.origin || '';
    const alive = () => { clearTimeout(quiet); quiet = setTimeout(() => ws?.close(), 20000); };
    const open = () => {
      ws = new WebSocket(origin.replace(/^http/, 'ws') + path);
      ws.onopen = () => { ws?.send(JSON.stringify(first())); alive(); };
      ws.onmessage = m => { alive(); let d: Record<string, unknown>; try { d = JSON.parse(String(m.data)) as Record<string, unknown>; } catch { return; } if (tries >= 0) { tries = 0; onState(true); } onMessage(d); };
      ws.onclose = e => { clearTimeout(quiet); if (over) return; onState(false); if (e.code === 1008) void this.me().catch(() => {}); again = setTimeout(open, Math.min(15000, 1000 * 2 ** tries++)); };
    };
    open();
    return () => { over = true; clearTimeout(again); clearTimeout(quiet); ws?.close(); };
  }
  /** Live events and positions of the transfers this person follows. Operators have none. */
  live(onMessage: (m: Raw.LiveMessage) => void, onState: (up: boolean) => void) {
    let last: number | undefined;
    return this.line('/api/live', () => ({ token: this.token, ...(last === undefined ? {} : { after: last }) }), m => { const id = (m.type === 'hello' ? m.last_id : m.id) as number | undefined; if (id !== undefined && (last === undefined || m.type !== 'hello')) last = id; onMessage(m as unknown as Raw.LiveMessage); }, onState);
  }
  tripEvents(id: string, onTrip: (t: TripView) => void, onState: (up: boolean) => void) { return this.line(`/trips/${enc(id)}/events`, () => ({ token: this.token }), m => { if (!m.ping) onTrip(m as unknown as TripView); }, onState); }
}
