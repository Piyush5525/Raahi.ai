import { ApiError, ConflictError, type RaahiApi, type TripStream } from './api';
import { Backend, toLine, type LatLon, type RoadDecision, type RoadIncident, type Role, type TripAlert, type TripView } from './backend';
import { lineLength } from './geo';
import type { ReportStage, GpsFix, Incident, IncidentCategory, LngLat, Maneuver, Place, Report, ReportReceipt, RoadStatus, Route, Session, Signal, StatusDecision, Trip } from './types';

/**
 * RaahiApi on the real server. The words and shapes of the two sides differ, and they are translated here, in one place.
 * What the server does not have says so (501). Nothing is made up: no lanes, no vehicle classes, no cameras, no signals.
 */
const SCREENS: Record<Role, Session['role']> = { sending_hospital: 'hospital', receiving_hospital: 'hospital', ambulance_service: 'dispatcher', driver: 'driver', operator: 'reviewer', authority: 'authority' };
const none = (what: string) => Promise.reject(new ApiError(501, `${what} is not available.`));

const STATUS: Record<RoadIncident['road_state'], RoadStatus> = { closed: 'closed', partial: 'partial', warning: 'uncertain', clear: 'open' };
const CATEGORY: Record<string, IncidentCategory> = { accident: 'crash', congestion: 'congestion', signal_fault: 'signal', blockage: 'blockage', breakdown: 'breakdown' };
const SOURCE: Record<string, string> = { app_user: 'App report', operator: 'Operator', authority: 'Authority notice', traffic_feed: 'Traffic feed', camera: 'Camera' };
const DECIDED: Record<string, string> = { close: 'Closed', partial: 'Partly blocked', open: 'Open', uncertain: 'Not certain', reopen: 'Reopened', request_evidence: 'Asked for more evidence' };
const COMPASS: Record<string, string> = { N: 'Northbound', NE: 'North-eastbound', E: 'Eastbound', SE: 'South-eastbound', S: 'Southbound', SW: 'South-westbound', W: 'Westbound', NW: 'North-westbound', both: 'Both directions', unknown: 'Direction not known' };
const capital = (s: string) => s.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
/** Joins pieces that follow each other; pieces that do not are left out, so that no line jumps over houses. */
export function joined(pieces: LatLon[][]): LngLat[] {
  const out: LatLon[] = [];
  for (const p of pieces) { const last = out.at(-1); if (!last) out.push(...p); else if (last[0] === p[0]?.[0] && last[1] === p[0]?.[1]) out.push(...p.slice(1)); }
  return toLine(out);
}
/** The stage of a report, from its status, the decision and the state of the road. */
export function reportStage(r: { status: string; road_state: string; decided: boolean; conflict?: boolean }): ReportStage {
  if (r.road_state === 'closed') return 'closed';
  if (r.status === 'reopened') return 'reopened';
  if (r.status === 'expired' || r.status === 'withdrawn') return 'over';
  if (r.road_state === 'partial') return 'partial';
  if (r.status === 'needs_review' || r.conflict) return 'disagree';
  return !r.decided ? 'unverified' : r.road_state === 'clear' ? 'open' : 'uncertain';
}
export function toIncident(i: RoadIncident): Incident {
  // what a report says is not what the road is: until somebody decides, it is uncertain, also when the report says that traffic moves
  const stage = reportStage({ ...i, decided: i.decision !== null });
  const here: LngLat = [i.lon, i.lat], line = joined((i.segments ?? []).map(s => s.coords)), path = line.length > 1 ? line : [here, here];
  const s = i.section, road = i.chosen?.road ?? (i.road.split(', ').filter(n => n !== 'unnamed road').join(', ') || 'Unnamed road'), junction = s?.from && s.to ? `${s.from} to ${s.to}` : s?.from ?? s?.to ?? road;
  return {
    id: i.id, category: CATEGORY[i.type] ?? 'other', edgeId: i.id, road, junction, direction: COMPASS[i.chosen?.direction ?? i.direction] ?? i.direction, towards: s?.to ?? '', from: path[0], to: path[path.length - 1], path,
    stage, status: ['unverified', 'disagree'].includes(stage) ? 'uncertain' : STATUS[i.road_state], needsReview: i.conflict || (i.decision === null && !['expired', 'withdrawn', 'reopened'].includes(i.status)), priority: { level: i.priority, reasons: i.priority_reasons }, delayMinutes: 0, blockedLanes: [], vehicleClass: 'all', version: i.version, cctv: 'none', conflict: i.conflict, chosen: i.chosen && { road: i.chosen.road, way: i.chosen.direction },
    evidence: (i.reports ?? []).map(r => ({ at: r.observed_at, source: SOURCE[r.source_type] ?? capital(r.source_type), text: `${{ closed: 'Nothing getting past', partial: 'Some lanes blocked', open: 'Traffic is moving', unsure: 'Not sure if vehicles pass' }[r.passability] ?? r.passability}${r.note ? `. ${r.note}` : ''}`, ...(r.ai_text ? { typed: r.ai_text } : {}) })),
    decisions: (i.audit ?? []).map(a => ({ at: a.at, reviewer: a.actor, text: `${DECIDED[a.action] ?? capital(a.action)}: ${a.reason}` })).reverse(),
    choices: (i.choices ?? []).map(c => ({ road: c.road, ways: c.directions.map(w => ({ key: w.key, label: `${COMPASS[w.key] ?? w.key}${w.towards ? `, towards ${w.towards}` : ''}`, path: joined(w.segments.map(x => x.coords)) })) })),
  };
}
/** A decision in the server's words. Opening a closed road is "reopen" there. */
export function toDecision(d: StatusDecision, wasClosed: boolean): RoadDecision {
  const action = d.status === 'closed' ? 'close' : d.status === 'partial' ? 'partial' : d.status === 'open' ? (wasClosed ? 'reopen' : 'open') : 'uncertain';
  return { action, reason: d.reason, expected_version: d.expectedVersion, ...(action === 'close' || action === 'partial' ? { road: d.road, direction: d.way } : {}) };
}

const TURN: Record<string, Maneuver> = { left: 'left', right: 'right' };
const turnOf = (action: string): Maneuver => TURN[/left|right/.exec(action)?.[0] ?? ''] ?? 'straight';
/** The server keeps one active route and, sometimes, one offer. */
export function toTrip(t: TripView, destination: Place): Trip {
  const r = t.route, km = (r?.metres ?? 0) / 1000, geometry = r ? toLine(r.coords) : [], before = Math.max(0, lineLength(geometry) - km);
  const steps = (r?.turns ?? []).map(s => ({ maneuver: turnOf(s.action), road: s.road, place: '', atKm: before + s.in_m / 1000 }));
  const main: Route[] = r ? [{ id: `route-${r.version}`, via: r.turns[0]?.road ?? '', geometry, steps: [...steps, { maneuver: 'arrive' as const, road: '', place: destination.name, atKm: before + km }], distanceKm: before + km, etaMinutes: r.eta_s / 60, restrictions: [] }] : [];
  const offer: Route[] = t.offer ? [{ id: `offer-${t.offer.id}`, via: 'Faster road', geometry: toLine(t.offer.coords), steps: [], distanceKm: lineLength(toLine(t.offer.coords)), etaMinutes: t.offer.eta_s / 60, restrictions: [] }] : [];
  return { id: t.id, destination, routeVersion: r?.version ?? 0, activeRouteId: main[0]?.id ?? '', routes: [...main, ...offer], routeAvailable: !!r };
}
const ALERT: Record<string, { status: RoadStatus; title: string; detail: string; say: string }> = {
  route_changed: { status: 'closed', title: 'New route', detail: 'The route was changed because of the road ahead.', say: 'New route active.' },
  warning: { status: 'uncertain', title: 'Unconfirmed report ahead', detail: 'An operator has not checked it yet. Your route stays the same.', say: 'Possible problem ahead. It is not confirmed.' },
  partial: { status: 'partial', title: 'Partly blocked ahead', detail: 'The road is open. Drive with care.', say: 'The road ahead is partly blocked.' },
  gate: { status: 'uncertain', title: 'Gate on this route', detail: 'Nobody has confirmed that it is open.', say: 'There is a gate on this route.' },
  offer: { status: 'partial', title: 'A faster way is available', detail: 'You choose. Your route stays the same until you accept.', say: 'A faster way is available.' },
  no_route: { status: 'closed', title: 'No open route', detail: 'Do not follow guidance. Use your judgement or call control.', say: 'No open route was found.' },
};

/** What the screens keep of a sign-in. */
export const sessionOf = (s: { token: string; username: string; role: Role }): Session => ({ token: s.token, name: s.username, role: SCREENS[s.role], account: s.role });
export class HttpApi implements RaahiApi {
  readonly server: Backend;
  private goals = new Map<string, Place>(); private seq = Date.now(); private closed = new Set<string>();
  constructor(server: Backend | string) { this.server = typeof server === 'string' ? new Backend(server) : server; }
  setToken(t: string | null) { this.server.setToken(t); }

  async signIn(username: string, password: string): Promise<Session> { return sessionOf(await this.server.login(username, password)); }
  /* Accounts are made by the owner of the server. There is no text message, so no code either. */
  signUp() { return none('Making an account'); }
  signInWithGoogle() { return none('Google sign-in'); }
  requestResetCode() { return none('Resetting a password'); }
  verifyResetCode() { return none('Resetting a password'); }
  setPassword() { return none('Resetting a password'); }

  private known(id: string): Place { return this.goals.get(id) ?? { id: '', name: 'Destination', detail: '', position: [0, 0], inCoverage: true }; }
  async createTrip(origin: LngLat, destination: Place) { const t = await this.server.startTrip([origin[1], origin[0]], [destination.position[1], destination.position[0]]); this.goals.set(t.id, destination); return toTrip(t, destination); }
  async getTrip(id: string) { return toTrip(await this.server.trip(id), this.known(id)); }
  async chooseRoute(id: string, routeId: string) {
    const offer = /^offer-(\d+)$/.exec(routeId);
    return toTrip(offer ? await this.server.detour(id, Number(offer[1]), true) : await this.server.trip(id), this.known(id));
  }
  async sendLocation(id: string, f: GpsFix) { await this.server.tripLocation(id, { seq: ++this.seq, lat: f.position[1], lon: f.position[0], ...(f.heading === undefined ? {} : { heading: f.heading }) }); }
  async endTrip(id: string) { await this.server.endTrip(id); this.goals.delete(id); }
  /** The server sends whole pictures of the trip; the phone wants single events. Each alert is told once. */
  subscribe(id: string, stream: TripStream) {
    const told = new Set<string>(); let up = false;
    return this.server.tripEvents(id, t => {
      for (const a of t.alerts) {
        const words = ALERT[a.kind]; if (!words || told.has(a.id)) continue;
        told.add(a.id); stream.onEvent(this.event(id, t, a, words));
      }
    }, state => { if (state !== up) { up = state; stream.onConnection(state); } });
  }
  private event(id: string, t: TripView, a: TripAlert, w: (typeof ALERT)[string]) {
    const type = a.kind === 'route_changed' ? 'reroute' as const : 'warning' as const;
    return { type, tripId: id, incidentId: a.id, incidentVersion: 1, routeVersion: t.route?.version ?? 0, timestamp: new Date().toISOString(), spokenMessage: w.say, status: w.status, title: w.title, detail: a.road ? `${a.road}. ${w.detail}` : w.detail, noRoute: a.kind === 'no_route', ...(t.route ? { minutesLeft: t.route.eta_s / 60 } : {}), ...(a.kind === 'offer' && t.offer ? { offer: { routeId: `offer-${t.offer.id}`, savesMinutes: Math.max(1, Math.round(t.offer.saving_s / 60)) } } : {}) };
  }

  async submitReport(r: Report): Promise<ReportReceipt> {
    const type = { accident: 'accident', blocked: 'blockage', slow_traffic: 'congestion', signal_problem: 'signal_fault', unsure: 'other' }[r.kind], passability = { all_moving: 'open', some_blocked: 'partial', none_passing: 'closed', unsure: 'unsure' }[r.passability];
    const done = await this.server.report({ lat: r.position[1], lon: r.position[0], type, passability, report_id: r.requestId, observed_at: r.observedAt, stopped_or_passenger: true });
    return { incidentId: done.incident_id ?? '', merged: done.incident_id !== null && !String(done.incident_id).endsWith(r.requestId) };
  }

  async listIncidents() { const l = (await this.server.incidents()).map(toIncident); this.closed = new Set(l.filter(i => i.status === 'closed').map(i => i.id)); return l; }
  async publishStatus(id: string, d: StatusDecision) {
    if ((d.status === 'closed' || d.status === 'partial') && !(d.road && d.way)) throw new ApiError(422, 'Choose the road and the direction.');
    try { return toIncident(await this.server.decide(id, toDecision(d, this.closed.has(id)))); }
    catch (e) { if (e instanceof ConflictError) throw new ConflictError(); throw e; }
  }
  async requestEvidence(id: string) { const i = (await this.server.incidents()).find(x => x.id === id); if (!i) throw new ApiError(404, 'This incident is gone.'); return toIncident(await this.server.decide(id, { action: 'request_evidence', reason: 'More evidence is needed', expected_version: i.version })); }
  /* Signals are not part of V1. The screens for them are kept but not shown. */
  listSignals(): Promise<Signal[]> { return none('Signal control'); }
  setSignal(_id: string, _mode: string, _confirmedBy?: string): Promise<Signal> { return none('Signal control'); }
}
