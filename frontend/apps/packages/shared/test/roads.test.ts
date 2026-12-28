import { describe, expect, it } from 'vitest';
import { ARCS, distanceKm, EDGES, edgeArcs, edgeLine, findPath, junction, lineLength, locateOnLine, type Arc, type LngLat } from '../src';
import { SampleApi } from './fakes/sampleApi';
import { SampleCareApi } from './fakes/sampleCare';

const at = (id: string) => junction(id).position, place = (id: string) => ({ id, name: id, detail: '', position: at(id), inCoverage: true });
/** Every straight piece of every road, both ways only where traffic may go both ways. */
const PIECES = new Set(ARCS.flatMap(a => a.line.slice(1).map((p, i) => `${a.line[i].join()}>${p.join()}`)));
const offRoad = (g: LngLat[], skip = 0) => g.slice(1).map((p, i) => `${g[i].join()}>${p.join()}`).slice(skip).filter(x => !PIECES.has(x));

describe('real roads', () => {
  it('joins every pair of junctions, one road leading into the next', () => {
    for (const a of ['CYB', 'RAJ', 'S56', 'MCC', 'VAT']) for (const b of ['HER', 'SIK', 'OLD', 'GHT', 'SUB']) {
      const p = findPath(at(a), at(b))!; expect(p, `${a}>${b}`).not.toBeNull();
      p.slice(1).forEach((x, i) => { expect(x.from).toBe(p[i].to); expect(x.id).not.toBe(p[i].back); });
      expect(distanceKm(p[0].line[0], at(a))).toBeLessThan(0.25); expect(distanceKm(p.at(-1)!.line.at(-1)!, at(b))).toBeLessThan(0.25);
    }
  });
  it('has a road, without gaps, for every named stretch', () => {
    for (const e of EDGES) { const p = edgeArcs(e.id); expect(p.length, e.id).toBeGreaterThan(0); p.slice(1).forEach((x, i) => expect(x.from, e.id).toBe(p[i].to)); }
  });
  it('takes the quickest way, and another one when a road is closed or slow', () => {
    const best = findPath(at('CYB'), at('RAJ'))!, shut = new Set(edgeArcs('IFF>SIG')), min = (a: Arc) => (60 * a.km) / a.kmh;
    expect(best.some(a => shut.has(a))).toBe(true);
    expect(findPath(at('CYB'), at('RAJ'), a => (shut.has(a) ? Infinity : min(a)))!.some(a => shut.has(a))).toBe(false);
    expect(findPath(at('CYB'), at('RAJ'), a => min(a) * (shut.has(a) ? 20 : 1))!.filter(a => shut.has(a)).reduce((s, a) => s + a.km, 0)).toBeLessThan(0.1);
    expect(findPath(at('CYB'), at('RAJ'), () => Infinity)).toBeNull();
  });
});
describe('lines on the map follow the roads', () => {
  it('for ambulances on the way and at pickup', async () => {
    for (const t of (await new SampleCareApi(0).listTransfers()).incoming) {
      expect(t.geometry.length).toBeGreaterThan(20); expect(offRoad(t.geometry)).toEqual([]);
      expect(locateOnLine(t.geometry, t.position!).offKm).toBeLessThan(0.2);
    }
  });
  it('for a new booking to any hospital, from the ambulance through the pickup', async () => {
    for (const to of ['H-PALM', 'H-SUN', 'H-LAKE']) {
      const c = new SampleCareApi(0); await c.addDocument('T-103', { kind: 'consent', fileName: 'c.pdf', file: null });
      const t = await c.book('T-103', { toHospitalId: to, ambulanceId: 'A-03', needIds: [] });
      expect(offRoad(t.geometry)).toEqual([]);
      expect(locateOnLine(t.geometry, t.from.position).offKm).toBeLessThan(0.25); expect(t.kmLeft).toBeCloseTo(lineLength(t.geometry), 1);
    }
  });
  it('for a trip, before and after a closure on the way', async () => {
    const api = new SampleApi(0), t = await api.createTrip(at('CYB'), place('RAJ')); for (const r of t.routes) expect(offRoad(r.geometry)).toEqual([]);
    api.subscribe(t.id, { onEvent: () => {}, onConnection: () => {} });
    const r = t.routes[0], here = r.geometry[4]; await api.sendLocation(t.id, { position: here, accuracyM: 5, timestamp: '' }); api.demo('closed');
    const n = (await api.getTrip(t.id)).routes[0];
    expect(offRoad(n.geometry, 1)).toEqual([]); expect(distanceKm(n.geometry[0], here)).toBeLessThan(0.01); expect(Number.isFinite(n.etaMinutes)).toBe(true);
  });
  it('for incidents', async () => { for (const i of await new SampleApi(0).listIncidents()) { expect(i.path).toEqual(edgeLine(i.edgeId)); expect(offRoad(i.path)).toEqual([]); } });
});
