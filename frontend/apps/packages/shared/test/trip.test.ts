import { describe, expect, it } from 'vitest';
import { checkMapboxToken, ConflictError, distanceKm, edgeLine, inGurugram, junction, lineLength, phoneError, pointAt, SUGGESTED_PLACES, TripSession, type GpsFix, type LngLat, type TripEvent } from '../src';
import { SampleApi } from './fakes/sampleApi';

const RAJ = SUGGESTED_PLACES[0], START = junction('CYB').position, tick = (ms = 30) => new Promise(r => setTimeout(r, ms));
const fix = (position: LngLat, accuracyM = 8): GpsFix => ({ position, accuracyM, timestamp: new Date().toISOString() });
async function drive() {
  const api = new SampleApi(0), trip = await api.createTrip(START, RAJ), spoken: string[] = [];
  const s = new TripSession(api, trip, { speak: t => spoken.push(t), onChange: () => {} });
  s.start(); await tick(650);
  return { api, s, spoken, trip };
}
/** Whether a line runs along the stretch the demo closes: NH 48 from IFFCO Chowk to Signature Tower. */
const steps = (g: LngLat[]) => g.slice(1).map((p, i) => `${g[i].join()}>${p.join()}`), closed = new Set(steps(edgeLine('IFF>SIG')));
const usesClosed = (g: LngLat[]) => steps(g).some(x => closed.has(x));
/** How much of that stretch a line drives along, from 0 to 1. A detour may join again just before its end. */
const shareOfJam = (g: LngLat[]) => g.slice(1).reduce((s, p, i) => s + (closed.has(`${g[i].join()}>${p.join()}`) ? distanceKm(g[i], p) : 0), 0) / lineLength(edgeLine('IFF>SIG'));

describe('routes', () => {
  it('stays inside Gurugram and offers an alternative', async () => {
    const t = await new SampleApi(0).createTrip(START, RAJ);
    expect(t.routes.length).toBe(2);
    for (const r of t.routes) for (let k = 0; k < lineLength(r.geometry); k += 0.2) expect(inGurugram(pointAt(r.geometry, k))).toBe(true);
  });
  it('rejects a destination outside the city', async () => {
    await expect(new SampleApi(0).createTrip(START, { ...RAJ, position: [77.219, 28.632] })).rejects.toThrow('Outside Gurugram coverage');
  });
});
describe('alerts', () => {
  it('warns once about an uncertain road and keeps the route', async () => {
    const { spoken, s } = await drive();
    expect(spoken).toEqual(['Possible obstruction ahead. Checking reports.']);
    expect(s.state.trip.routeVersion).toBe(1);
  });
  it('reroutes around a verified closure and avoids the closed direction', async () => {
    const { api, s, spoken } = await drive();
    expect(usesClosed(s.state.route.geometry)).toBe(true);
    api.demo('closed'); await tick();
    expect(s.state.trip.routeVersion).toBe(2);
    expect(usesClosed(s.state.route.geometry)).toBe(false);
    expect(spoken.at(-1)).toBe('Road closed ahead. New route active.');
  });
  it('announces the new route only after it has loaded', async () => {
    const { api, s, spoken } = await drive(), real = api.getTrip.bind(api);
    let release = () => {}; const gate = new Promise<void>(r => { release = r; });
    api.getTrip = async id => { await gate; return real(id); };
    api.demo('closed'); await tick();
    expect(spoken).toHaveLength(1); expect(s.state.alert?.title).toBe('Road closed ahead');
    release(); await tick();
    expect(spoken.at(-1)).toContain('New route active');
  });
  it('says so when no legal route is left', async () => {
    const { api, s, spoken } = await drive();
    api.demo('closed_no_route'); await tick();
    expect(s.state.alert?.noRoute).toBe(true); expect(spoken.at(-1)).toContain('No route available within Gurugram');
  });
  it.each(['heavy_traffic', 'partial'] as const)('%s: offers a faster route but leaves the choice to the driver', async k => {
    const { api, s } = await drive();
    api.demo(k); await tick();
    expect(s.state.alert?.offer?.savesMinutes).toBeGreaterThanOrEqual(3); expect(s.state.trip.routeVersion).toBe(1);
    expect(shareOfJam(s.state.route.geometry)).toBeCloseTo(1);
    await s.takeOffer();
    expect(s.state.trip.routeVersion).toBe(2); expect(shareOfJam(s.state.route.geometry)).toBeLessThan(0.05);
  });
  it('adds the queue to the arrival time when traffic is heavy', async () => {
    const { api, s } = await drive(), before = s.state.minutesLeft;
    api.demo('heavy_traffic'); await tick();
    expect(s.state.minutesLeft).toBeGreaterThan(before + 6); expect(s.state.alert?.label).toBe('Heavy traffic');
  });
  it('ignores duplicates, older versions and alerts after the trip ends', async () => {
    const { s, spoken, trip } = await drive(), n = spoken.length;
    const e: TripEvent = { type: 'warning', tripId: trip.id, incidentId: 'X', incidentVersion: 5, routeVersion: 1, timestamp: '', spokenMessage: 'five', status: 'uncertain', title: '', detail: '' };
    await s.onEvent(e); await s.onEvent(e); await s.onEvent({ ...e, incidentVersion: 4, spokenMessage: 'four' });
    expect(spoken.slice(n)).toEqual(['five']);
    await s.end(); await s.onEvent({ ...e, incidentVersion: 9, spokenMessage: 'late' });
    expect(spoken).not.toContain('late');
  });
  it('does not warn about a road that is already behind the driver', async () => {
    const { api, s, spoken } = await drive(), n = spoken.length;
    s.onLocation(fix(pointAt(s.state.route.geometry, 5.5)));
    api.demo('closed'); await tick();
    expect(spoken).toHaveLength(n);
  });
});
describe('phone conditions', () => {
  it('pauses for weak GPS, old fixes and leaving Gurugram, then recovers', async () => {
    const { s } = await drive();
    s.onLocation(fix(pointAt(s.state.route.geometry, 1))); expect(s.state.gps).toBe('ok'); expect(s.state.km).toBeCloseTo(1, 1);
    s.onLocation(fix(START, 200)); expect(s.state.gps).toBe('lost');
    s.onLocation(fix(pointAt(s.state.route.geometry, 1.2))); expect(s.state.gps).toBe('ok');
    s.onLocation(fix([77.219, 28.632])); expect(s.state.gps).toBe('outside');
  });
  it('loads a route it missed while offline', async () => {
    const { api, s } = await drive(), real = s.onEvent.bind(s);
    await s.onConnection(false); expect(s.state.online).toBe(false);
    s.onEvent = async () => {}; api.demo('closed'); s.onEvent = real;
    await s.onConnection(true); expect(s.state.online).toBe(true); expect(s.state.trip.routeVersion).toBe(2);
  });
});
describe('review', () => {
  const d = { status: 'closed' as const, vehicleClass: 'all' as const, blockedLanes: [true, true, true], reason: 'Authority confirmed' };
  it('rejects a decision based on an old version', async () => {
    const api = new SampleApi(0); await api.publishStatus('GP-042', { ...d, expectedVersion: 1 });
    await expect(api.publishStatus('GP-042', { ...d, expectedVersion: 1 })).rejects.toBeInstanceOf(ConflictError);
  });
  it('needs fresh confirmation to reopen, and a source to confirm an outage', async () => {
    const api = new SampleApi(0);
    await expect(api.publishStatus('GP-039', { ...d, status: 'open', expectedVersion: 4 })).rejects.toThrow('new confirmation');
    await expect(api.setSignal('IFF', 'outage')).rejects.toThrow('cannot confirm');
  });
  it('counts a repeated report once', async () => {
    const api = new SampleApi(0), r = { requestId: 'a', position: START, kind: 'accident' as const, passability: 'unsure' as const, observedAt: new Date().toISOString() };
    const a = await api.submitReport(r), n = (await api.listIncidents()).length, b = await api.submitReport(r);
    expect(b).toEqual(a); expect((await api.listIncidents()).length).toBe(n);
  });
});
it('refuses a secret Mapbox token and checks phone numbers', () => {
  expect(() => checkMapboxToken('sk.abc')).toThrow(); expect(checkMapboxToken('pk.abc')).toBe('pk.abc'); expect(phoneError('98765 43210')).toBe(''); expect(phoneError('12345')).not.toBe('');
});
