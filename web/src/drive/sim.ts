// The SIMULATED ambulance: moving along a route's points. Positions are [lat, lon].
import type { LatLon } from "../shared/MapView";

const M_PER_DEG = 111320;
const flat = ([lat, lon]: LatLon, lat0: number): [number, number] =>
  [lon * M_PER_DEG * Math.cos((lat0 * Math.PI) / 180), lat * M_PER_DEG];
const gap = (a: LatLon, b: LatLon) => {
  const [ax, ay] = flat(a, a[0]), [bx, by] = flat(b, a[0]);
  return Math.hypot(bx - ax, by - ay);
};

export const pathLength = (path: LatLon[]) => path.slice(1).reduce((sum, p, i) => sum + gap(path[i], p), 0);

function segment(path: LatLon[], distance: number): { a: LatLon; b: LatLon; part: number } {
  let left = Math.max(distance, 0);
  for (let i = 1; i < path.length; i++) {
    const length = gap(path[i - 1], path[i]);
    if (left <= length || i === path.length - 1) {
      return { a: path[i - 1], b: path[i], part: length ? Math.min(left / length, 1) : 0 };
    }
    left -= length;
  }
  return { a: path[0], b: path[0], part: 0 };
}

export function along(path: LatLon[], distance: number): LatLon {
  const { a, b, part } = segment(path, distance);
  return [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
}

export function headingAt(path: LatLon[], distance: number) {
  const { a, b } = segment(path, distance);
  const [ax, ay] = flat(a, a[0]), [bx, by] = flat(b, a[0]);
  const degrees = ((Math.atan2(bx - ax, by - ay) * 180) / Math.PI + 360) % 360;
  return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.floor((degrees + 22.5) / 45) % 8];
}

/** How far along the path the point nearest to `at` is: the first such place, so a loop is not skipped. */
export function nearest(path: LatLon[], at: LatLon) {
  let best = Infinity, where = 0, before = 0;
  for (let i = 1; i < path.length; i++) {
    const [px, py] = flat(at, at[0]), [ax, ay] = flat(path[i - 1], at[0]), [bx, by] = flat(path[i], at[0]);
    const dx = bx - ax, dy = by - ay, square = dx * dx + dy * dy;
    const t = square ? Math.min(Math.max(((px - ax) * dx + (py - ay) * dy) / square, 0), 1) : 0;
    const off = Math.hypot(px - ax - t * dx, py - ay - t * dy);
    if (off < best - 1) { best = off; where = before + t * Math.sqrt(square); }
    before += Math.sqrt(square);
  }
  return where;
}

/** Degrees from north of the movement from a to b, or null if it is too small to tell. */
export function bearing(a: LatLon, b: LatLon): number | null {
  const [ax, ay] = flat(a, a[0]), [bx, by] = flat(b, a[0]);
  return Math.hypot(bx - ax, by - ay) < 1 ? null : ((Math.atan2(bx - ax, by - ay) * 180) / Math.PI + 360) % 360;
}
