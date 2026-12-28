import type { JourneyStart, JourneyEnd, LatLon } from './backend';

/**
 * A test journey without a patient, counted on the device itself. The places stay here: only numbers leave (see `summary`).
 * The state is plain data, so that a page or an app can keep it over a restart.
 */
export interface JourneyRun {
  id: string; startedAt: number; destination: string; etaS: number; path: LatLon[]; goal: LatLon; nearM: number; gapS: number;
  fixes: number; accuracySum: number; accuracyN: number; accuracyWorst: number | null; lastAt: number; gaps: number; gapLongest: number; gapTotal: number; deviation: number | null; reachedAt: number | null;
  /** The time a map provider foretold, for this screen only. It is never sent anywhere. */
  other: { name: string; seconds: number } | null;
}
export interface JourneyFix { lat: number; lon: number; at: number; accuracy_m: number | null }

const metres = (a: LatLon, b: LatLon) => Math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * Math.cos((a[0] * Math.PI) / 180));
/** Metres from a place to the nearest part of a line. */
export function offLine(p: LatLon, line: LatLon[]): number | null {
  if (line.length < 2) return null;
  const wide = 111320 * Math.cos((p[0] * Math.PI) / 180); let best = Infinity;
  for (let i = 1; i < line.length; i++) {
    const x = (line[i - 1][1] - p[1]) * wide, y = (line[i - 1][0] - p[0]) * 111320, u = (line[i][1] - p[1]) * wide, v = (line[i][0] - p[0]) * 111320, long = (u - x) ** 2 + (v - y) ** 2, t = long ? Math.max(0, Math.min(1, -(x * (u - x) + y * (v - y)) / long)) : 0;
    best = Math.min(best, Math.hypot(x + t * (u - x), y + t * (v - y)));
  }
  return best;
}
export const begin = (s: JourneyStart, destination: string, now: number): JourneyRun => ({
  id: s.journey.id, startedAt: now, destination, etaS: s.journey.etas.own ?? 0, path: s.path, goal: s.goal, nearM: s.near_m, gapS: s.gap_s, fixes: 0, accuracySum: 0, accuracyN: 0, accuracyWorst: null,
  lastAt: now, gaps: 0, gapLongest: 0, gapTotal: 0, deviation: null, reachedAt: null, other: s.other?.seconds ? { name: s.other.name, seconds: s.other.seconds } : null,
});
/** A silence counts from its first second, once it is longer than the limit. */
const silence = (r: JourneyRun, until: number) => { const s = (until - r.lastAt) / 1000; return s > r.gapS ? { gaps: r.gaps + 1, gapLongest: Math.max(r.gapLongest, Math.round(s)), gapTotal: r.gapTotal + Math.round(s) } : {}; };
/** One more position. An older one than the last, or one from before the start, is left out; a position that is too vague says nothing about the way. */
export function step(r: JourneyRun, f: JourneyFix): JourneyRun {
  if (f.at < r.lastAt || r.reachedAt !== null) return r;
  const here: LatLon = [f.lat, f.lon], sharp = f.accuracy_m !== null && f.accuracy_m <= 50, off = sharp ? offLine(here, r.path) : null;
  return { ...r, ...silence(r, f.at), fixes: r.fixes + 1, lastAt: f.at, accuracySum: r.accuracySum + (f.accuracy_m ?? 0), accuracyN: r.accuracyN + (f.accuracy_m === null ? 0 : 1),
    accuracyWorst: f.accuracy_m === null ? r.accuracyWorst : Math.max(r.accuracyWorst ?? 0, f.accuracy_m), deviation: off === null ? r.deviation : Math.max(r.deviation ?? 0, off),
    reachedAt: metres(here, r.goal) <= r.nearM && (f.accuracy_m ?? 999) <= r.nearM ? f.at : null };
}
/** What is sent when the journey ends. If the destination was seen, the time ends there, not when somebody pressed the button. */
export function summary(run: JourneyRun, now: number, finished: boolean): JourneyEnd {
  const end = run.reachedAt ?? now, r = { ...run, ...silence(run, end) }, tenth = (x: number) => Math.round(x * 10) / 10, elapsed = Math.max(0, Math.round((end - r.startedAt) / 1000));
  return { finished, reached: r.reachedAt !== null, elapsed_s: elapsed, fixes: r.fixes, accuracy_mean_m: r.accuracyN ? tenth(r.accuracySum / r.accuracyN) : null, accuracy_worst_m: r.accuracyWorst === null ? null : tenth(r.accuracyWorst),
    gaps: r.gaps, gap_longest_s: r.gapLongest, gap_total_s: Math.min(elapsed, r.gapTotal), deviation_max_m: r.deviation === null ? null : Math.round(r.deviation) };
}
