import { bearing, distanceKm, lineLength } from './geo';
import { ROAD_NAMES, ROAD_ROWS } from './roads.data';
import type { LngLat } from './types';

/** One direction of travel on one piece of real road, between two places where roads meet. */
export interface Arc { id: number; from: number; to: number; road: string; kmh: number; km: number; line: LngLat[]; /** The same road the other way, or -1 on a one-way road. */ back: number }

export const ARCS: Arc[] = [];
const NODES: LngLat[] = [], OUT: Arc[][] = [];
for (const [from, to, name, kmh, oneWay, ...steps] of ROAD_ROWS) {
  const line: LngLat[] = [];
  for (let i = 0, x = 0, y = 0; i < steps.length; i += 2) line.push([(x += steps[i]) / 1e5, (y += steps[i + 1]) / 1e5]);
  const km = lineLength(line), id = ARCS.length, road = ROAD_NAMES[name];
  ARCS.push({ id, from, to, road, kmh, km, line, back: oneWay ? -1 : id + 1 });
  if (!oneWay) ARCS.push({ id: id + 1, from: to, to: from, road, kmh, km, line: [...line].reverse(), back: id });
  NODES[from] = line[0]; NODES[to] = line[line.length - 1];
}
for (const a of ARCS) (OUT[a.from] ??= []).push(a);

export const arcMinutes = (a: Arc) => (60 * a.km) / a.kmh;
/** The change of direction from one road to the next: below 0 is left, above 0 is right. */
export const turnBetween = (a: Arc, b: Arc) => ((bearing(b.line[0], b.line[1]) - bearing(a.line[a.line.length - 2], a.line[a.line.length - 1]) + 540) % 360) - 180;
/** ASSUMPTION: what a turn costs, so a route does not zigzag to save a few metres. */
const turnMinutes = (a: Arc, b: Arc) => { const t = Math.abs(turnBetween(a, b)); return t > 150 ? 1.5 : t > 45 ? 0.3 : 0; };

/** Where a road trip may start or end: the road ends near a place, since both sides of a divided road count. */
function near(p: LngLat): { node: number; km: number }[] {
  const all = NODES.map((n, node) => ({ node, km: distanceKm(n, p) })).sort((a, b) => a.km - b.km);
  return all.filter((x, i) => i === 0 || x.km < Math.max(0.2, all[0].km + 0.06)).slice(0, 20);
}
/** Reaching the road from the place itself is slow, so the nearest side of the road usually wins. */
const WALK_KMH = 6;

/** A heap of [cost, arc id], smallest cost first. */
class Queue {
  private a: [number, number][] = [];
  get size() { return this.a.length; }
  push(v: [number, number]) { const a = this.a; let i = a.push(v) - 1; while (i > 0) { const p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; [a[p], a[i]] = [a[i], a[p]]; i = p; } }
  pop(): [number, number] { const a = this.a, top = a[0], end = a.pop()!; if (a.length) { a[0] = end; for (let i = 0; ;) { let c = 2 * i + 1; if (c >= a.length) break; if (c + 1 < a.length && a[c + 1][0] < a[c][0]) c++; if (a[i][0] <= a[c][0]) break; [a[c], a[i]] = [a[i], a[c]]; i = c; } } return top; }
}

/**
 * The quickest way along real roads, or null when there is none. One-way roads are respected. `minutes` gives the
 * time for each piece of road, and Infinity for one that is closed. A trip already under way passes the piece of road
 * it is on, so the route goes on from its far end and never turns back on the spot.
 */
export function findPath(from: LngLat | Arc, to: LngLat, minutes: (a: Arc) => number = arcMinutes): Arc[] | null {
  const goal = new Map(near(to).map(x => [x.node, (60 * x.km) / WALK_KMH])), cost = new Map<number, number>(), via = new Map<number, number>(), q = new Queue();
  const reach = (a: Arc, c: number, prev: number) => { const total = c + minutes(a); if (total < (cost.get(a.id) ?? Infinity)) { cost.set(a.id, total); via.set(a.id, prev); q.push([total, a.id]); } };
  let best = Infinity, last = -1;
  if (Array.isArray(from)) for (const s of near(from)) for (const a of OUT[s.node] ?? []) reach(a, (60 * s.km) / WALK_KMH, -1);
  else { if (goal.has(from.to)) return []; for (const a of OUT[from.to] ?? []) if (a.id !== from.back) reach(a, turnMinutes(from, a), -1); }
  while (q.size) {
    const [c, id] = q.pop(), a = ARCS[id];
    if (c >= best) break;
    if (c > cost.get(id)!) continue;
    const end = goal.get(a.to);
    if (end !== undefined && c + end < best) { best = c + end; last = id; }
    for (const b of OUT[a.to] ?? []) if (b.id !== a.back) reach(b, c + turnMinutes(a, b), id);
  }
  if (last < 0) return null;
  const path: Arc[] = [];
  for (let id = last; id >= 0; id = via.get(id)!) path.unshift(ARCS[id]);
  return path;
}
/** One line through all the pieces, without repeating the points where they join. */
export const joinLines = (lines: LngLat[][]): LngLat[] => lines.flat().filter((p, i, all) => !i || p[0] !== all[i - 1][0] || p[1] !== all[i - 1][1]);
/** The roads from one place to another, through any places between. Each leg goes on from where the last one ended. */
export function tripPath(...places: LngLat[]): Arc[] | null {
  const path: Arc[] = [];
  for (let i = 1; i < places.length; i++) { const leg = findPath(path[path.length - 1] ?? places[0], places[i]); if (!leg) return null; path.push(...leg); }
  return path;
}
export const pathLine = (path: Arc[]) => joinLines(path.map(a => a.line));
/** The same as a line to draw. Empty when no road joins the places. */
export const roadLine = (...places: LngLat[]) => pathLine(tripPath(...places) ?? []);
