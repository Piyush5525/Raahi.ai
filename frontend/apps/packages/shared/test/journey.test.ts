import { describe, expect, it } from 'vitest';
import type { JourneyStart } from '../src/backend';
import { begin, offLine, step, summary } from '../src/journey';

// a made-up straight road to the north, about 1.1 km long
const path: [number, number][] = [[28.44, 77.04], [28.45, 77.04]], T = 1_000_000;
const start = { journey: { id: 'j', etas: { own: 120 } }, path, goal: [28.45, 77.04], near_m: 100, gap_s: 20, other: null } as unknown as JourneyStart;
const at = (s: number, lat: number, lon = 77.04, accuracy_m: number | null = 8) => ({ at: T + s * 1000, lat, lon, accuracy_m });

describe('a test journey', () => {
  it('ends when the destination is reached, not when the button is pressed', () => { const r = [at(5, 28.441), at(15, 28.445), at(30, 28.4495)].reduce(step, begin(start, 'x', T)); expect(summary(r, T + 500_000, true)).toMatchObject({ reached: true, elapsed_s: 30, fixes: 3, gaps: 0, accuracy_mean_m: 8, deviation_max_m: 0 }); });
  it('counts a silence of the GPS from its first second', () => { const r = [at(5, 28.441), at(65, 28.443)].reduce(step, begin(start, 'x', T)); expect(summary(r, T + 100_000, false)).toMatchObject({ reached: false, elapsed_s: 100, gaps: 2, gap_longest_s: 60, gap_total_s: 95 }); });
  it('makes nothing up without any position', () => expect(summary(begin(start, 'x', T), T + 10_000, false)).toMatchObject({ fixes: 0, accuracy_mean_m: null, accuracy_worst_m: null, deviation_max_m: null, gaps: 0 }));
  it('leaves an older position out', () => expect(step(step(begin(start, 'x', T), at(10, 28.441)), at(3, 28.449)).fixes).toBe(1));
  it('measures how far it leaves the route, but not with a vague position', () => { expect(offLine([28.445, 77.041], path)).toBeCloseTo(97.9, 0); expect(step(begin(start, 'x', T), at(5, 28.445, 77.05, 900)).deviation).toBeNull(); });
  it('sends no place', () => expect(JSON.stringify(summary(step(begin(start, 'x', T), at(5, 28.441)), T + 9000, true))).not.toMatch(/28\.|77\.|"(lat|lon|path|goal)"/));
});
