import { afterEach, describe, expect, it, vi } from 'vitest';
import { Backend, ConflictError, HttpApi, type Raw } from '../src';
import type { RoadIncident, TripView } from '../src/backend';
import { reportStage, toDecision, toIncident, toTrip } from '../src/httpApi';

const answer = (status: number, body: unknown) => vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })));
afterEach(() => vi.unstubAllGlobals());
const incident = (more: Partial<RoadIncident> = {}): RoadIncident => ({ id: 'i1', version: 3, status: 'reported', road_state: 'warning', type: 'accident', priority: 'high', priority_reasons: [], sources: 1, direction: 'unknown', lat: 28.45, lon: 77.05, road: 'unnamed road, Vikas Marg', chosen: null, conflict: false, age_s: 5, evidence_requested: false, decision: null, choices: [{ road: 'Vikas Marg', directions: [{ key: 'NE', towards: 'IFFCO Chowk', from: null, to: null, length_m: 100, two_way: true, trips: 0, segments: [{ road: 'Vikas Marg', level: '', heading: 'NE', coords: [[28.45, 77.05], [28.451, 77.051]] }] }] }], ...more });

describe('sign-in', () => {
  it.each([['sending_hospital', 'hospital'], ['receiving_hospital', 'hospital'], ['ambulance_service', 'dispatcher'], ['driver', 'driver'], ['operator', 'reviewer'], ['authority', 'authority']] as const)('%s keeps its own account', async (role, screens) => {
    answer(200, { token: 't', role, username: 'x' } satisfies Raw.LoginOut);
    await expect(new HttpApi('http://a').signIn('x', 'y')).resolves.toEqual({ token: 't', name: 'x', role: screens, account: role });
  });
  it('has no made-up ways in', async () => { const api = new HttpApi('http://a'); for (const f of [api.signInWithGoogle(), api.requestResetCode(), api.verifyResetCode(), api.setPassword(), api.signUp()]) await expect(f).rejects.toMatchObject({ status: 501 }); });
});
describe('answers of the server', () => {
  it('sends the token in a header and never in the address', async () => { answer(200, { cases: [] }); const b = new Backend('http://a/'); b.setToken('secret'); await b.cases(); const [url, init] = vi.mocked(fetch).mock.calls[0]; expect(String(url)).toBe('http://a/api/cases'); expect((init!.headers as Record<string, string>).Authorization).toBe('Bearer secret'); });
  it('ends the session once the sign-in is over', async () => { answer(401, { detail: 'log in again' }); const b = new Backend('http://a'), over = vi.fn(); b.onExpired = over; await expect(b.login('a', 'b')).rejects.toMatchObject({ status: 401 }); expect(over).not.toHaveBeenCalled(); b.setToken('t'); await expect(b.cases()).rejects.toThrow('Log in again'); expect(over).toHaveBeenCalledOnce(); });
  it('says a conflict and a bad field in words', async () => { answer(409, { detail: { message: 'someone was faster' } }); await expect(new Backend('http://a').cases()).rejects.toBeInstanceOf(ConflictError); answer(422, { detail: [{ loc: ['body', 'contact_person'], msg: 'is too long' }] }); await expect(new Backend('http://a').cases()).rejects.toThrow('contact person: is too long'); });
});
describe('road reports', () => {
  it('is uncertain until somebody decides, with no made-up delay or lanes', () => { const i = toIncident(incident()); expect(i).toMatchObject({ status: 'uncertain', needsReview: true, road: 'Vikas Marg', category: 'crash', delayMinutes: 0, blockedLanes: [], cctv: 'none' }); expect(i.choices![0].ways[0]).toMatchObject({ key: 'NE', label: 'North-eastbound, towards IFFCO Chowk', path: [[77.05, 28.45], [77.051, 28.451]] }); });
  it('never shows an unchecked report as open, partly blocked or closed', () => {
    for (const road_state of ['clear', 'warning'] as const) expect(toIncident(incident({ road_state }))).toMatchObject({ stage: 'unverified', status: 'uncertain' });
    expect(toIncident(incident({ road_state: 'clear', decision: 'open', conflict: true }))).toMatchObject({ stage: 'disagree', status: 'uncertain', needsReview: true });
  });
  it.each([['closed', 'closed', true, 'closed'], ['verified', 'partial', true, 'partial'], ['verified', 'clear', true, 'open'], ['verified', 'warning', true, 'uncertain'], ['reopened', 'clear', true, 'reopened'], ['expired', 'clear', false, 'over'], ['withdrawn', 'clear', false, 'over'], ['needs_review', 'partial', true, 'partial'], ['needs_review', 'warning', true, 'disagree'], ['needs_review', 'closed', true, 'closed']])('tells the stage of %s / %s', (status, road_state, decided, stage) => expect(reportStage({ status, road_state, decided })).toBe(stage));
  it('tells the operator the words of the driver when AI filled in the report', () => {
    const report = { report_id: 'r', source_type: 'app_user', source_id: 's', observed_at: '2026-12-29T05:00:00Z', passability: 'closed', direction: 'unknown', note: null, age_s: 5 };
    const [read, plain] = toIncident(incident({ reports: [{ ...report, ai_text: 'road band hai' }, report] } as Partial<RoadIncident>)).evidence;
    expect(read.typed).toBe('road band hai');
    expect(plain).not.toHaveProperty('typed');
  });
  it('shows the road that was decided', () => expect(toIncident(incident({ road_state: 'closed', decision: 'close', chosen: { road: 'Vikas Marg', direction: 'NE' } }))).toMatchObject({ status: 'closed', needsReview: false, direction: 'North-eastbound', chosen: { road: 'Vikas Marg', way: 'NE' } }));
  it('closes one direction, and reopens only a closed road', () => {
    const d = { vehicleClass: 'all' as const, blockedLanes: [], reason: 'seen', expectedVersion: 3, road: 'Vikas Marg', way: 'NE' };
    expect(toDecision({ ...d, status: 'closed' }, false)).toEqual({ action: 'close', reason: 'seen', expected_version: 3, road: 'Vikas Marg', direction: 'NE' });
    expect(toDecision({ ...d, status: 'open' }, true).action).toBe('reopen'); expect(toDecision({ ...d, status: 'open' }, false).action).toBe('open'); expect(toDecision({ ...d, status: 'uncertain' }, false)).not.toHaveProperty('road');
  });
  it('sends the chosen road as words, never as a segment', async () => {
    const seen: string[] = []; vi.stubGlobal('fetch', vi.fn(async (_u: string, o: RequestInit) => { seen.push(String(o.body)); return new Response('{}', { status: 201 }); }));
    const b = new Backend('http://a'), r = { lat: 1, lon: 2, type: 'accident', passability: 'open' };
    await b.report({ ...r, road: 'Vikas Marg', note: 'left lane' }); await b.report({ ...r, road: 'unnamed road' });
    expect(JSON.parse(seen[0])).toEqual({ ...r, note: 'On Vikas Marg. left lane' }); expect(JSON.parse(seen[1])).toEqual(r);
  });
  it('refuses a closure without a direction', async () => expect(new HttpApi('http://a').publishStatus('i1', { status: 'closed', vehicleClass: 'all', blockedLanes: [], reason: 'x', expectedVersion: 1 })).rejects.toMatchObject({ status: 422 }));
});
it('says when a trip has no route, and turns places round for the map', () => {
  const t: TripView = { id: 't', status: 'active', position: null, route: null, message: '', gps_ok: true, arrived: false, offer: null, alerts: [], next_turn: null, closed: [], revision: 1 }, goal = { id: 'H1', name: 'Medanta', detail: '', position: [77.04, 28.43] as [number, number], inCoverage: true };
  expect(toTrip(t, goal)).toMatchObject({ routeAvailable: false, routes: [] });
  const r = toTrip({ ...t, route: { version: 2, coords: [[28.45, 77.05], [28.46, 77.05]], metres: 1112, eta_s: 120, eta_low_s: 90, eta_high_s: 200, turns: [{ in_m: 500, action: 'left', road: 'Vikas Marg' }], label: '' } }, goal);
  expect(r.routes[0].geometry[0]).toEqual([77.05, 28.45]); expect(r.routes[0].steps.map(s => s.maneuver)).toEqual(['left', 'arrive']); expect(r.routes[0].etaMinutes).toBe(2);
});
