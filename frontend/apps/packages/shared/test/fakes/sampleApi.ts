/** Test-only stand-in for the backend. The apps always use HttpApi. */
import { ApiError, ConflictError, type RaahiApi, type TripStream } from '../../src/api';
import { distanceKm, lineFrom, lineLength, locateOnLine } from '../../src/geo';
import { edge, edgeArcs, edgeLine, EDGES, inGurugram, junction, JUNCTIONS } from '../../src/gurugram';
import { arcMinutes, findPath, joinLines, turnBetween, type Arc } from '../../src/roads';
import { formatDistance } from '../../src/validate';
import { type GpsFix, type Incident, type IncidentCategory, type LngLat, type Place, type Report, type RoadStatus, type Route, type Session, type Signal, type SignalMode, STATUS_LABEL, type StatusDecision, type Trip, type TripEvent, PASS_LABEL, REPORT_LABEL } from '../../src/types';

const ago = (min: number) => new Date(Date.now() - min * 60000).toISOString();
const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
const wait = (ms: number) => new Promise(r => setTimeout(r, ms));

function incident(id: string, category: IncidentCategory, edgeId: string, status: RoadStatus, extra: Partial<Incident>): Incident {
  const e = edge(edgeId);
  return { id, category, edgeId, road: e.road, junction: junction(e.from).name, direction: e.direction, towards: junction(e.to).name, from: junction(e.from).position, to: junction(e.to).position, path: edgeLine(e.id), status, needsReview: false, delayMinutes: 0, blockedLanes: [false, false, false], vehicleClass: 'all', version: 1, cctv: 'none', evidence: [], decisions: [], ...extra };
}
const sampleIncidents = (): Incident[] => [
  incident('GP-042', 'crash', 'IFF>SIG', 'uncertain', { needsReview: true, cctv: 'offline', evidence: [{ at: ago(3), source: 'App report', text: 'Passenger reports a collision' }, { at: ago(2), source: 'Authority notice', text: 'Obstruction reported, access not confirmed' }, { at: ago(6), source: 'Signal feed', text: 'Offline since this time' }] }),
  incident('GP-043', 'congestion', 'RAJ>HER', 'open', { needsReview: true, delayMinutes: 5, evidence: [{ at: ago(9), source: 'GPS traffic pattern', text: 'Unusual slowing. No crash reported' }] }),
  incident('GP-041', 'crash', 'SUB>VAT', 'partial', { delayMinutes: 6, version: 3, blockedLanes: [true, false, false], vehicleClass: 'car', cctv: 'live', evidence: [{ at: ago(24), source: 'CCTV', text: 'Lane 1 obstructed. Cars crossing in lanes 2 and 3' }, { at: ago(22), source: 'App report', text: '2 matching reports merged' }], decisions: [{ at: ago(20), reviewer: 'R. Mehta', text: 'Set to Partial' }] }),
  incident('GP-039', 'crash', 'HER>RAJ', 'closed', { version: 4, blockedLanes: [true, true, true], evidence: [{ at: ago(72), source: 'Authority notice', text: 'Road closed for recovery work' }], decisions: [{ at: ago(70), reviewer: 'S. Rao', text: 'Set to Closed' }] }),
];

interface Live { trip: Trip; at: LngLat; stream?: TripStream; }
export type DemoScenario = 'uncertain' | 'accident_open' | 'heavy_traffic' | 'partial' | 'closed' | 'closed_no_route' | 'reopened';

/** A small in-memory backend with the behaviour described in the project documents. */
export class SampleApi implements RaahiApi {
  private incidents = sampleIncidents();
  private signals: Signal[] = [
    { id: 'IFF', junction: 'IFFCO Chowk', position: junction('IFF').position, mode: 'unknown', feedLive: false, checkedAt: ago(6) },
    { id: 'RAJ', junction: 'Rajiv Chowk', position: junction('RAJ').position, mode: 'adaptive', feedLive: true, checkedAt: ago(1) },
    { id: 'SUB', junction: 'Subhash Chowk', position: junction('SUB').position, mode: 'fixed', feedLive: true, checkedAt: ago(1) }];
  private live = new Map<string, Live>();
  private seen = new Map<string, { incidentId: string; merged: boolean }>();
  /** The roads behind each route, with where each one starts and ends along it. */
  private roads = new Map<string, { e: Arc; start: number; end: number }[]>();
  private blockAll = false;
  private n = 0;
  constructor(private delayMs = 250) {}
  setToken() {}

  private session(role: Session['role'] = 'reviewer'): Session { return { token: 'sample', name: 'Sample user', role }; }
  async signIn() { await wait(this.delayMs); return this.session(); }
  async signUp() { await wait(this.delayMs); return this.session('driver'); }
  async signInWithGoogle() { await wait(this.delayMs); return this.session(); }
  async requestResetCode() { await wait(this.delayMs); }
  async verifyResetCode() { await wait(this.delayMs); return { resetToken: 'sample' }; }
  async setPassword() { await wait(this.delayMs); return this.session(); }

  /* ---- routing ---- */
  private on(e: Arc) { return this.incidents.filter(i => edgeArcs(i.edgeId).includes(e)); }
  /** Minutes to drive one piece of road now. The delay of an incident is shared out along its stretch. */
  private cost = (e: Arc): number => this.on(e).reduce((s, i) => i.status === 'closed' ? Infinity : s + (i.delayMinutes * e.km) / edge(i.edgeId).km, arcMinutes(e));
  private toRoute(edges: Arc[], lead?: { at: LngLat; edge: Arc }): Route {
    const all = lead ? [lead.edge, ...edges] : edges, lines = all.map(e => e.line);
    if (lead) lines[0] = lineFrom(lead.edge.line, lead.at);
    const geometry = joinLines(lines), steps: Route['steps'] = [], pieces: { e: Arc; start: number; end: number }[] = [];
    let run = 0;
    all.forEach((e, i) => { const start = run; run += lineLength(lines[i]); pieces.push({ e, start, end: run }); });
    /* A step for each new road name, and for each sharp turn. Short links without a name belong to the road they lead to. */
    let road = all[0]?.road ?? '';
    for (let i = 1; i < all.length; i++) {
      const turn = turnBetween(all[i - 1], all[i]), name = all[i].road || (all.slice(i).find(e => e.road)?.road ?? road), sharp = Math.abs(turn) > 45;
      if (sharp || (name !== road && all[i].road)) steps.push({ maneuver: turn < -24 ? 'left' : turn > 24 ? 'right' : 'straight', road: name || 'the next road', place: nearestJunction(all[i].line[0]).name, atKm: pieces[i].start });
      if (sharp || all[i].road) road = name;
    }
    const id = `r${++this.n}`, end = geometry[geometry.length - 1], byName = new Map<string, number>();
    steps.push({ maneuver: 'arrive', road: road || 'the road', place: nearestJunction(end).name, atKm: run });
    for (const x of pieces) if (x.e.road) byName.set(x.e.road, (byName.get(x.e.road) ?? 0) + x.end - x.start);
    this.roads.set(id, pieces);
    const met = this.incidents.filter(i => edgeArcs(i.edgeId).some(e => all.includes(e)));
    return { id, via: [...byName].sort((a, b) => b[1] - a[1]).slice(0, 2).map(x => x[0]).join(' and ') || 'local roads', geometry, steps, distanceKm: run, etaMinutes: Math.max(1, Math.round(this.minutes(pieces, 0))),
      restrictions: met.map(i => ({ incidentId: i.id, status: i.status, junction: i.junction, direction: i.direction, delayMinutes: i.delayMinutes })) };
  }

  async createTrip(origin: LngLat, destination: Place) {
    await wait(this.delayMs);
    if (!inGurugram(origin) || !inGurugram(destination.position)) throw new ApiError(422, 'Outside Gurugram coverage');
    if (distanceKm(origin, destination.position) < 0.3) throw new ApiError(422, 'You are already there. Choose a place further away.');
    this.blockAll = false;
    const best = findPath(origin, destination.position, this.cost), routes: Route[] = [];
    if (best) {
      routes.push(this.toRoute(best));
      const used = new Set(best), alt = findPath(origin, destination.position, e => this.cost(e) * (used.has(e) ? 1.9 : 1));
      /* A second route that is mostly the same roads is not a real choice. */
      if (alt && km(alt.filter(e => used.has(e))) < 0.7 * km(alt)) routes.push(this.toRoute(alt));
    }
    const trip: Trip = { id: `trip-${++this.n}`, destination, routeVersion: 1, activeRouteId: routes[0]?.id ?? '', routes, routeAvailable: routes.length > 0 };
    this.live.set(trip.id, { trip, at: origin });
    return clone(trip);
  }
  private must(id: string) { const t = this.live.get(id); if (!t) throw new ApiError(404, 'This trip has ended.'); return t; }
  async getTrip(id: string) { await wait(this.delayMs); return clone(this.must(id).trip); }
  async chooseRoute(id: string, routeId: string) { const { trip } = this.must(id); if (trip.routes.some(r => r.id === routeId) && trip.activeRouteId !== routeId) { trip.activeRouteId = routeId; trip.routeVersion++; } return clone(trip); }
  async sendLocation(id: string, fix: GpsFix) { const t = this.live.get(id); if (t) t.at = fix.position; }
  async endTrip(id: string) { this.live.delete(id); }
  subscribe(id: string, stream: TripStream) {
    const t = this.live.get(id);
    if (t) { t.stream = stream; stream.onConnection(true); setTimeout(() => this.incidents.forEach(i => this.tell(i, false)), 600); }
    return () => { if (t) t.stream = undefined; };
  }

  /** Works out what one incident means for every running trip that still has it ahead. */
  private tell(i: Incident, wasClosed: boolean) {
    for (const t of this.live.values()) {
      if (!t.stream) continue;
      const r = t.trip.routes.find(x => x.id === t.trip.activeRouteId);
      if (!r) continue;
      const here = locateOnLine(r.geometry, t.at).km, roads = this.roads.get(r.id) ?? [], stretch = new Set(edgeArcs(i.edgeId)), hit = roads.find(x => stretch.has(x.e) && x.start > here), cur = roads.find(x => x.end > here)?.e;
      const base = { tripId: t.trip.id, incidentId: i.id, incidentVersion: i.version, timestamp: new Date().toISOString(), status: i.status, segment: i.path };
      const send = (e: Pick<TripEvent, 'type' | 'spokenMessage' | 'title' | 'detail'> & Partial<TripEvent>) => t.stream?.onEvent({ ...base, routeVersion: t.trip.routeVersion, ...e });
      if (wasClosed && i.status === 'open') { send({ type: 'clearance', spokenMessage: 'Road open again.', title: 'Road open again', detail: `${i.junction}, ${i.direction.toLowerCase()}.` }); continue; }
      /* Someone already on the stretch has to drive out of it, so there is nothing to change. */
      if (!hit || !cur || stretch.has(cur)) continue;
      const where = `${i.junction}, ${formatDistance(hit.start - here)} ahead.`;
      const detour = this.blockAll ? null : findPath(cur, t.trip.destination.position, this.cost);
      if (i.status === 'closed') {
        if (!detour) { t.trip.routeAvailable = false; send({ type: 'warning', noRoute: true, spokenMessage: 'Road closed ahead. No route available within Gurugram.', title: 'Road closed ahead', detail: 'Choose a different destination, or end the trip.' }); continue; }
        const route = this.toRoute(detour, { at: t.at, edge: cur });
        t.trip.routes = [route]; t.trip.activeRouteId = route.id; t.trip.routeVersion++;
        send({ type: 'reroute', spokenMessage: 'Road closed ahead. New route active.', title: 'New route active', detail: `Avoiding ${i.junction} ${i.direction.toLowerCase()}. Arrival time updated.` });
      } else if (i.status === 'partial' || i.delayMinutes >= 3) {
        const slow = i.status === 'partial';
        const now = this.remaining(r, here), alt = detour && this.toRoute(detour, { at: t.at, edge: cur }), saves = alt ? Math.round(now - alt.etaMinutes) : 0;
        /* The documents propose a minimum saving of three minutes for optional detours. */
        const offer = alt && saves >= 3 ? { routeId: alt.id, savesMinutes: saves } : undefined;
        if (alt && offer) t.trip.routes = [...t.trip.routes.filter(x => x.id === r.id), alt];
        send({ type: 'warning', offer, minutesLeft: Math.round(now), label: slow ? 'Partial' : 'Heavy traffic', spokenMessage: slow ? 'One lane blocked. A detour could save time.' : 'Slow traffic ahead.', title: slow ? 'One lane blocked' : offer ? 'Faster route available' : 'Delay likely', detail: `${where} ${slow ? '' : 'All lanes open. '}${offer ? `Another route is about ${saves} min faster.` : `Adds about ${i.delayMinutes} min.`}` });
      } else if (i.status === 'uncertain') send({ type: 'warning', spokenMessage: 'Possible obstruction ahead. Checking reports.', title: 'Possible obstruction', detail: `${where} Checking reports.` });
      else if (i.category === 'crash') send({ type: 'warning', spokenMessage: 'Accident ahead. Traffic is moving.', title: 'Accident ahead', detail: `${where} Traffic is moving.` });
    }
  }
  private minutes(pieces: { e: Arc; start: number; end: number }[], from: number) { return pieces.filter(x => x.end > from).reduce((s, x) => s + (this.cost(x.e) * (x.end - Math.max(from, x.start))) / x.e.km, 0); }
  private remaining(r: Route, here: number) { return this.minutes(this.roads.get(r.id) ?? [], here); }

  async submitReport(r: Report) {
    await wait(this.delayMs);
    const again = this.seen.get(r.requestId);
    if (again) return again;
    const e = (r.edgeId && EDGES.find(x => x.id === r.edgeId)) || [...EDGES].sort((a, b) => off(a.id, r.position) - off(b.id, r.position))[0];
    const note = { at: r.observedAt, source: 'App report', text: `${REPORT_LABEL[r.kind]}. ${PASS_LABEL[r.passability]}` }, same = this.incidents.find(i => i.edgeId === e.id);
    let receipt;
    if (same) { same.evidence.unshift(note); same.needsReview = true; receipt = { incidentId: same.id, merged: true }; }
    else { const id = `GP-${String(44 + this.seen.size).padStart(3, '0')}`; const i = incident(id, r.kind === 'slow_traffic' ? 'congestion' : r.kind === 'signal_problem' ? 'signal' : 'crash', e.id, 'uncertain', { needsReview: true, evidence: [note] }); this.incidents.unshift(i); receipt = { incidentId: id, merged: false }; }
    this.seen.set(r.requestId, receipt);
    return receipt;
  }

  /* ---- dashboard ---- */
  async listIncidents() { return clone(this.incidents); }
  private find(id: string) { const i = this.incidents.find(x => x.id === id); if (!i) throw new ApiError(404, 'This incident no longer exists.'); return i; }
  async publishStatus(id: string, d: StatusDecision) {
    await wait(this.delayMs);
    const i = this.find(id), wasClosed = i.status === 'closed';
    if (d.expectedVersion !== i.version) throw new ConflictError();
    if (wasClosed && d.status === 'open' && !d.freshConfirmation) throw new ApiError(422, 'Reopening needs new confirmation.');
    Object.assign(i, { status: d.status, vehicleClass: d.vehicleClass, blockedLanes: d.blockedLanes, needsReview: d.status === 'uncertain', delayMinutes: d.status === 'partial' ? 7 : 0, version: i.version + 1 });
    i.decisions.unshift({ at: new Date().toISOString(), reviewer: 'You', text: `Set to ${STATUS_LABEL[d.status]}. ${d.reason}` });
    this.tell(i, wasClosed);
    return clone(i);
  }
  async requestEvidence(id: string) { const i = this.find(id); i.evidence.unshift({ at: new Date().toISOString(), source: 'Evidence requested', text: 'Sent to the control room and nearby officers' }); return clone(i); }
  async listSignals() { return clone(this.signals); }
  async setSignal(id: string, mode: SignalMode, confirmedBy?: string) {
    const s = this.signals.find(x => x.id === id);
    if (!s) throw new ApiError(404, 'This signal no longer exists.');
    if (mode === 'outage' && !confirmedBy) throw new ApiError(422, 'A missing feed alone cannot confirm a fault.');
    Object.assign(s, { mode, confirmedBy, checkedAt: new Date().toISOString() });
    return clone(s);
  }

  /** For demonstrations on the phone: change the road just after IFFCO Chowk. */
  demo(s: DemoScenario) {
    const i = this.find('GP-042'), wasClosed = i.status === 'closed';
    this.blockAll = s === 'closed_no_route';
    i.status = ({ uncertain: 'uncertain', accident_open: 'open', heavy_traffic: 'open', partial: 'partial', closed: 'closed', closed_no_route: 'closed', reopened: 'open' } as const)[s];
    i.category = s === 'heavy_traffic' ? 'congestion' : 'crash';
    i.delayMinutes = s === 'heavy_traffic' ? 9 : s === 'partial' ? 7 : 0;
    i.version++;
    this.tell(i, wasClosed || s === 'reopened');
  }
}
const off = (id: string, p: LngLat) => locateOnLine(edgeLine(id), p).offKm;
const km = (arcs: Arc[]) => arcs.reduce((s, e) => s + e.km, 0);
const nearestJunction = (p: LngLat) => JUNCTIONS.reduce((a, b) => (distanceKm(b.position, p) < distanceKm(a.position, p) ? b : a));
