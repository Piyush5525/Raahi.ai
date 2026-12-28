import type { LngLat } from '@raahi/shared';

/** How the traffic moves on one part of the way ahead. `unknown` means that nobody has measured it lately: never draw that as clear. */
export type AheadLevel = 'clear' | 'slow' | 'heavy' | 'unknown';
/** From and to are kilometres along the line of the trip, from its start. */
export interface AheadPart { fromKm: number; toKm: number; level: AheadLevel }

export const AHEAD_COLOR: Record<AheadLevel, string> = { clear: '#0b8f55', slow: '#f5b301', heavy: '#dc2f2f', unknown: '#6a70f2' };
export const AHEAD_LABEL: Record<AheadLevel, string> = { clear: 'Clear', slow: 'Slow', heavy: 'Very slow', unknown: 'No live traffic' };

/**
 * Splits the way still to drive by its traffic. `now` and `end` are map units along the line (1 unit = 100 m).
 * Gaps, and everything without data, are `unknown`.
 */
export function trafficParts(traffic: AheadPart[] | undefined, now: number, end: number): { a: number; b: number; level: AheadLevel }[] {
  const out: { a: number; b: number; level: AheadLevel }[] = [];
  const add = (a: number, b: number, level: AheadLevel) => {
    if (b - a < 0.02) return;
    const last = out[out.length - 1];
    if (last && last.level === level) last.b = b;
    else out.push({ a, b, level });
  };
  let at = now;
  for (const t of [...(traffic ?? [])].sort((x, y) => x.fromKm - y.fromKm)) {
    const a = Math.max(at, t.fromKm * 10), b = Math.min(end, t.toKm * 10);
    if (b <= a) continue;
    add(at, a, 'unknown');
    add(a, b, t.level);
    at = b;
  }
  add(at, end, 'unknown');
  return out;
}

const KM_LON = 97.8, KM_LAT = 111;
/** The stretches of a line whose traffic is known, for the maps that draw flat lines. */
export function measured(line: LngLat[], traffic: AheadPart[] | undefined): { line: LngLat[]; level: AheadLevel }[] {
  return (traffic ?? []).filter(p => p.level !== 'unknown').map(p => {
    const out: LngLat[] = [];
    let run = 0;
    for (let i = 1; i < line.length; i++) {
      const a = line[i - 1], b = line[i], d = Math.hypot((b[0] - a[0]) * KM_LON, (b[1] - a[1]) * KM_LAT);
      if (d > 0 && run + d >= p.fromKm && run <= p.toKm) {
        const at = (km: number): LngLat => { const t = Math.min(1, Math.max(0, (km - run) / d)); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; };
        if (!out.length) out.push(at(p.fromKm));
        out.push(at(p.toKm));
      }
      run += d;
    }
    return { line: out, level: p.level };
  });
}
