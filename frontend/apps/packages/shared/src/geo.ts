import type { LngLat } from './types';
const R = 6371, rad = Math.PI / 180;

export function distanceKm(a: LngLat, b: LngLat): number {
  const dLat = (b[1] - a[1]) * rad, dLng = (b[0] - a[0]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
export function bearing(a: LngLat, b: LngLat): number {
  const y = Math.sin((b[0] - a[0]) * rad) * Math.cos(b[1] * rad);
  const x = Math.cos(a[1] * rad) * Math.sin(b[1] * rad) - Math.sin(a[1] * rad) * Math.cos(b[1] * rad) * Math.cos((b[0] - a[0]) * rad);
  return (Math.atan2(y, x) / rad + 360) % 360;
}
export const compass = (deg: number) => ['Northbound', 'Eastbound', 'Southbound', 'Westbound'][Math.round(deg / 90) % 4];

export function lineLength(line: LngLat[]): number {
  let s = 0;
  for (let i = 1; i < line.length; i++) s += distanceKm(line[i - 1], line[i]);
  return s;
}
/** The point `km` along a line. */
export function pointAt(line: LngLat[], km: number): LngLat {
  for (let i = 1; i < line.length; i++) {
    const d = distanceKm(line[i - 1], line[i]);
    if (km <= d && d > 0) { const t = Math.max(0, km / d); return [line[i - 1][0] + (line[i][0] - line[i - 1][0]) * t, line[i - 1][1] + (line[i][1] - line[i - 1][1]) * t]; }
    km -= d;
  }
  return line[line.length - 1];
}
/** The rest of a line, from the place on it nearest to `p`. */
export function lineFrom(line: LngLat[], p: LngLat): LngLat[] {
  const { km } = locateOnLine(line, p), rest: LngLat[] = [pointAt(line, km)];
  for (let i = 1, run = 0; i < line.length; i++) { run += distanceKm(line[i - 1], line[i]); if (run > km + 1e-6) rest.push(line[i]); }
  return rest.length > 1 ? rest : [rest[0], line[line.length - 1]];
}
/** Nearest place on a line: how far along it, and how far off it. */
export function locateOnLine(line: LngLat[], p: LngLat): { km: number; offKm: number } {
  const kx = Math.cos(p[1] * rad);
  let best = { km: 0, offKm: Infinity }, run = 0;
  for (let i = 1; i < line.length; i++) {
    const a = line[i - 1], b = line[i], dx = (b[0] - a[0]) * kx, dy = b[1] - a[1], l2 = dx * dx + dy * dy;
    const t = l2 ? Math.max(0, Math.min(1, (((p[0] - a[0]) * kx) * dx + (p[1] - a[1]) * dy) / l2)) : 0;
    const q: LngLat = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], off = distanceKm(p, q), seg = distanceKm(a, b);
    if (off < best.offKm) best = { km: run + seg * t, offKm: off };
    run += seg;
  }
  return best;
}
export function insidePolygon(p: LngLat, ring: LngLat[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i], b = ring[j];
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < ((b[0] - a[0]) * (p[1] - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}
