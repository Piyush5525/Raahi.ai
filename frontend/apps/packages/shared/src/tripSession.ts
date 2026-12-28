import { type RaahiApi } from './api';
import { locateOnLine } from './geo';
import { inGurugram } from './gurugram';
import type { GpsFix, LngLat, RoadStatus, Route, RouteStep, Trip, TripEvent } from './types';

export interface AlertCard { status: RoadStatus; label?: string; title: string; detail: string; segment?: TripEvent['segment']; offer?: TripEvent['offer']; noRoute?: boolean }
export interface TripState {
  trip: Trip; route: Route; position: LngLat; heading?: number;
  /** Distance travelled along the current route. */
  km: number;
  nextStep: RouteStep | null; metersToStepKm: number;
  minutesLeft: number; kmLeft: number; drivenKm: number;
  gps: 'ok' | 'lost' | 'outside'; online: boolean; lastSync: number;
  alert: AlertCard | null; arrived: boolean; ended: boolean;
}
interface Options { speak(text: string): void; onChange(s: TripState): void; now?: () => number }

/**
 * Runs one trip on the phone and applies the rules in the project documents:
 *  - ignore older versions, and never repeat the same warning aloud
 *  - announce a new route only after it has loaded
 *  - after reconnecting, fetch the latest trip before showing anything else
 *  - pause turns when GPS is lost or the driver leaves Gurugram
 *  - after the trip ends, an old alert can never interrupt
 */
export class TripSession {
  state: TripState;
  private seen = new Map<string, number>();
  private stop?: () => void;
  private lastFix: number;
  private wasOffline = false;
  private now: () => number;
  constructor(private api: RaahiApi, trip: Trip, private opt: Options) {
    this.now = opt.now ?? Date.now;
    const route = trip.routes.find(r => r.id === trip.activeRouteId)!;
    this.lastFix = this.now();
    this.state = { trip, route, position: route.geometry[0], km: 0, nextStep: null, metersToStepKm: 0, minutesLeft: route.etaMinutes, kmLeft: route.distanceKm, drivenKm: 0, gps: 'ok', online: true, lastSync: this.now(), alert: null, arrived: false, ended: false };
    this.measure();
  }
  start() { this.stop = this.api.subscribe(this.state.trip.id, { onEvent: e => void this.onEvent(e), onConnection: ok => void this.onConnection(ok) }); }

  private set(p: Partial<TripState>) { if (this.state.ended) return; this.state = { ...this.state, ...p }; this.opt.onChange(this.state); }
  private measure() {
    const { route, km } = this.state, next = route.steps.find(s => s.atKm > km + 0.01) ?? null, kmLeft = Math.max(0, route.distanceKm - km);
    this.state = { ...this.state, nextStep: next, metersToStepKm: next ? next.atKm - km : 0, kmLeft, minutesLeft: Math.max(1, Math.round(route.etaMinutes * (kmLeft / Math.max(0.01, route.distanceKm)))) };
  }

  onLocation(fix: GpsFix) {
    if (this.state.ended) return;
    const t = Date.parse(fix.timestamp);
    if (t < this.lastFix - 1000) return;            // an older sample arrived late
    this.lastFix = Math.max(this.lastFix, t);
    void this.api.sendLocation(this.state.trip.id, fix).catch(() => {});
    if (!inGurugram(fix.position)) return this.set({ gps: 'outside', position: fix.position });
    if (fix.accuracyM > 60) return this.set({ gps: 'lost' });
    const at = locateOnLine(this.state.route.geometry, fix.position), km = Math.max(this.state.km, at.offKm < 0.15 ? at.km : this.state.km);
    this.state = { ...this.state, drivenKm: this.state.drivenKm + (km - this.state.km), km };
    this.measure();
    this.set({ gps: 'ok', position: fix.position, heading: fix.heading, arrived: this.state.kmLeft < 0.05 });
  }
  /** Call every few seconds. No fix for a while means turns can no longer be trusted. */
  checkGps(maxAgeMs = 15000) { if (this.state.gps === 'ok' && this.now() - this.lastFix > maxAgeMs) this.set({ gps: 'lost' }); }

  async onConnection(ok: boolean) {
    if (!ok) { this.wasOffline = true; return this.set({ online: false }); }
    if (this.wasOffline) { this.wasOffline = false; try { await this.refresh(); } catch { return; } }
    this.set({ online: true, lastSync: this.now() });
  }
  private async refresh() { const t = await this.api.getTrip(this.state.trip.id); if (t.routeVersion > this.state.trip.routeVersion) this.use(t); return t; }
  private use(trip: Trip) {
    const route = trip.routes.find(r => r.id === trip.activeRouteId);
    if (!route || this.state.ended) return;
    this.state = { ...this.state, trip, route, km: locateOnLine(route.geometry, this.state.position).km };
    this.measure();
    this.opt.onChange(this.state);
  }

  async onEvent(e: TripEvent) {
    if (this.state.ended || e.tripId !== this.state.trip.id) return;
    if (e.routeVersion < this.state.trip.routeVersion) return;
    if ((this.seen.get(e.incidentId) ?? -1) >= e.incidentVersion) return;
    this.seen.set(e.incidentId, e.incidentVersion);
    if (e.type === 'reroute') {
      this.set({ alert: { status: e.status, title: 'Road closed ahead', detail: 'Looking for a new route. Do not enter the closed road.', segment: e.segment } });
      try { const t = await this.api.getTrip(e.tripId); if (this.state.ended) return; if (t.routeVersion <= this.state.trip.routeVersion) return; this.use(t); }
      catch { return this.set({ alert: { status: e.status, title: 'Road closed ahead', detail: 'The new route has not loaded. Guidance is unavailable.', noRoute: true } }); }
    }
    if (this.seen.get(e.incidentId) !== e.incidentVersion) return; // something newer arrived while loading
    if (e.minutesLeft !== undefined && this.state.kmLeft > 0.05 && e.type !== 'reroute') { const { route, kmLeft } = this.state; this.state = { ...this.state, route: { ...route, etaMinutes: (e.minutesLeft * route.distanceKm) / kmLeft } }; this.measure(); }
    this.set({ lastSync: this.now(), alert: { status: e.status, label: e.label, title: e.title, detail: e.detail, segment: e.segment, offer: e.offer, noRoute: e.noRoute } });
    if (!this.state.ended) this.opt.speak(e.spokenMessage);
  }
  async takeOffer() {
    const o = this.state.alert?.offer;
    if (!o) return;
    const t = await this.api.chooseRoute(this.state.trip.id, o.routeId);
    this.use(t);
    this.set({ alert: null });
    this.opt.speak('New route active.');
  }
  dismissAlert() { this.set({ alert: null }); }
  async end() {
    if (this.state.ended) return;
    this.state = { ...this.state, ended: true };
    this.stop?.();
    await this.api.endTrip(this.state.trip.id).catch(() => {});
  }
}
