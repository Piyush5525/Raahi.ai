import { ApiError, ConflictError, type RaahiApi, type TripStream } from './api';
import type { GpsFix, Incident, LngLat, Place, Report, ReportReceipt, RoadStatus, Session, Signal, SignalMode, StatusDecision, Trip, TripEvent } from './types';

/** The database calls it "unknown"; the interface says "uncertain". Convert in this one place. */
const status = (s: string): RoadStatus => (s === 'unknown' ? 'uncertain' : (s as RoadStatus));
const inc = (i: Incident): Incident => ({ ...i, status: status(i.status), path: i.path?.length > 1 ? i.path : [i.from, i.to] });
const trip = (t: Trip): Trip => ({ ...t, routes: t.routes.map(r => ({ ...r, restrictions: r.restrictions.map(x => ({ ...x, status: status(x.status) })) })) });

export class HttpApi implements RaahiApi {
  private token: string | null = null;
  constructor(private base: string) { this.base = base.replace(/\/$/, ''); }
  setToken(t: string | null) { this.token = t; }

  private async call<T>(method: string, path: string, body?: unknown): Promise<T> {
    const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 12000);
    try {
      const res = await fetch(this.base + path, {
        method, signal: stop.signal,
        headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}) },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      if (res.status === 409) throw new ConflictError();
      if (!res.ok) {
        const d = await res.json().catch(() => null) as { detail?: unknown } | null;
        throw new ApiError(res.status, typeof d?.detail === 'string' ? d.detail : res.status === 401 ? 'Your phone number or password is not right.' : res.status === 403 ? 'Your account cannot do this.' : 'Something went wrong. Try again.');
      }
      return (res.status === 204 ? undefined : await res.json()) as T;
    } finally { clearTimeout(timer); }
  }

  signIn(phone: string, password: string) { return this.call<Session>('POST', '/auth/login', { phone, password }); }
  signUp(phone: string, password: string) { return this.call<Session>('POST', '/auth/register', { phone, password }); }
  signInWithGoogle(idToken: string) { return this.call<Session>('POST', '/auth/google', { idToken }); }
  requestResetCode(phone: string) { return this.call<void>('POST', '/auth/password/code', { phone }); }
  verifyResetCode(phone: string, code: string) { return this.call<{ resetToken: string }>('POST', '/auth/password/verify', { phone, code }); }
  setPassword(resetToken: string, password: string) { return this.call<Session>('POST', '/auth/password', { resetToken, password }); }

  async createTrip(origin: LngLat, destination: Place) { return trip(await this.call<Trip>('POST', '/trips', { origin, destination, vehicleClass: 'car' })); }
  async getTrip(id: string) { return trip(await this.call<Trip>('GET', `/trips/${encodeURIComponent(id)}`)); }
  async chooseRoute(id: string, routeId: string) { return trip(await this.call<Trip>('POST', `/trips/${encodeURIComponent(id)}/route`, { routeId })); }
  sendLocation(id: string, fix: GpsFix) { return this.call<void>('POST', `/trips/${encodeURIComponent(id)}/location`, fix); }
  endTrip(id: string) { return this.call<void>('POST', `/trips/${encodeURIComponent(id)}/end`); }

  /** Reconnects by itself, waiting a little longer each time. The token goes in the first message, never in the address. */
  subscribe(id: string, stream: TripStream) {
    let ws: WebSocket | null = null, tries = 0, closed = false, timer: ReturnType<typeof setTimeout> | undefined;
    const open = () => {
      ws = new WebSocket(`${this.base.replace(/^http/, 'ws')}/trips/${encodeURIComponent(id)}/events`);
      ws.onopen = () => { tries = 0; ws?.send(JSON.stringify({ type: 'auth', token: this.token })); stream.onConnection(true); };
      ws.onmessage = m => { try { const e = JSON.parse(String(m.data)) as TripEvent; if (e.incidentId) stream.onEvent({ ...e, status: status(e.status) }); } catch { /* ignore a message we cannot read */ } };
      ws.onclose = () => { if (closed) return; stream.onConnection(false); timer = setTimeout(open, Math.min(30000, 1000 * 2 ** tries++)); };
    };
    open();
    return () => { closed = true; clearTimeout(timer); ws?.close(); };
  }
  submitReport(r: Report) { return this.call<ReportReceipt>('POST', '/reports', r); }

  async listIncidents() { return (await this.call<Incident[]>('GET', '/incidents')).map(inc); }
  async publishStatus(id: string, d: StatusDecision) { return inc(await this.call<Incident>('POST', `/incidents/${encodeURIComponent(id)}/status`, { ...d, status: d.status === 'uncertain' ? 'unknown' : d.status })); }
  async requestEvidence(id: string) { return inc(await this.call<Incident>('POST', `/incidents/${encodeURIComponent(id)}/evidence-requests`)); }
  listSignals() { return this.call<Signal[]>('GET', '/signals'); }
  setSignal(id: string, mode: SignalMode, confirmedBy?: string) { return this.call<Signal>('POST', `/signals/${encodeURIComponent(id)}/status`, { mode, confirmedBy }); }
}
