import { CITY_BOUNDARY, edgeLine, EDGES, insidePolygon, junction, JUNCTIONS, type Incident, type LngLat } from '@raahi/shared';
import { AHEAD_COLOR, trafficParts } from './ahead';
import { calm, STATUS_COLOR, type CityEngine, type CityTrip, type Move } from './engine';

/** A 3D city drawn on a plain 2D canvas, so it also works on computers without WebGL. Buildings are decorative. */
type P2 = [number, number]; type P3 = [number, number, number];
const flat = (p: LngLat): P2 => [(p[0] - 77.06) * 97.8, (p[1] - 28.45) * 111];
const Q = Object.fromEntries(JUNCTIONS.map(j => [j.id, flat(j.position)])) as Record<string, P2>, CITY = CITY_BOUNDARY.map(flat), CELL = 0.3;
const gap = (a: P2, b: P2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const hash = (x: number, y: number) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const toLine = (p: P2, a: P2, b: P2) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy))); return Math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t); };
/** Each stretch along its real road, and the place and heading any distance along it. */
const LINE = Object.fromEntries(EDGES.map(e => [e.id, edgeLine(e.id).map(flat)])) as Record<string, P2[]>;
const lengthOf = (l: P2[]) => l.reduce((s, p, i) => (i ? s + gap(l[i - 1], p) : 0), 0);
const along = (l: P2[], km: number) => { let i = 1; while (i < l.length - 1 && km > gap(l[i - 1], l[i])) km -= gap(l[i - 1], l[i++]); const a = l[i - 1], b = l[i], d = gap(a, b) || 1, dx = (b[0] - a[0]) / d, dy = (b[1] - a[1]) / d; return { p: [a[0] + dx * km, a[1] + dy * km] as P2, dx, dy }; };
const middle = (i: Incident) => { const l = i.path.map(flat); return along(l, lengthOf(l) * 0.4).p; };
const ROADS = EDGES.filter((_, i) => i % 2 === 0).map(e => { const l = LINE[e.id], km = lengthOf(l), dashes: [P2, P2][] = []; for (let k = 0.2; k < km - 0.2; k += 0.3) dashes.push([along(l, k).p, along(l, k + 0.12).p]); return { l, dashes }; });
const PARKS: [P2, number][] = [[flat([77.067, 28.4655]), 0.55], [flat([77.115, 28.46]), 1.2], [flat([77.108, 28.405]), 1.2], [flat([77.02, 28.41]), 0.6]];

interface Tile { x: number; y: number; m: P2; q: number; city: boolean; park: boolean; size: number; height: number; tone: number; tree: boolean }
const TILES: Tile[] = [];
/** How far past the city outline the made-up surroundings reach, thinning out on the way, so no view ends in empty space. */
const OUTSKIRTS = 11;
const outside = (p: P2) => (insidePolygon(p, CITY) ? 0 : Math.min(...CITY.map((a, k) => toLine(p, a, CITY[(k + 1) % CITY.length]))));
const [X0, X1, Y0, Y1] = [Math.min(...CITY.map(p => p[0])) - OUTSKIRTS, Math.max(...CITY.map(p => p[0])) + OUTSKIRTS, Math.min(...CITY.map(p => p[1])) - OUTSKIRTS, Math.max(...CITY.map(p => p[1])) + OUTSKIRTS];
for (let i = Math.floor(X0 / CELL); i < X1 / CELL; i++) for (let j = Math.floor(Y0 / CELL); j < Y1 / CELL; j++) {
  const x = i * CELL, y = j * CELL, m: P2 = [x + CELL / 2, y + CELL / 2];
  const inCity = [m, [x, y] as P2, [x + CELL, y + CELL] as P2].every(p => insidePolygon(p, CITY)), out = inCity ? 0 : outside(m);
  /* Outside the city: the same kind of blocks, fewer the further out, with no roads and no towers. */
  if (!inCity && (out > OUTSKIRTS || hash(i * 7 + 3, j * 13 + 1) > 0.75 - (0.75 * out) / OUTSKIRTS)) continue;
  const q = hash(i * 3 + 1, j * 5 + 2), u = hash(m[0] * 7, m[1] * 11), park = PARKS.some(k => gap(m, k[0]) < k[1]) || (!inCity && hash(Math.floor(i / 4), Math.floor(j / 4)) < 0.18), road = inCity ? Math.min(...ROADS.flatMap(r => r.l.slice(1).map((b, k) => toLine(m, r.l[k], b)))) : 1;
  const tower = !inCity ? 0 : gap(m, Q.CYB) < 0.9 || gap(m, Q.IFF) < 0.55 || gap(m, Q.SIK) < 0.6 ? 1 : gap(m, Q.RAJ) < 0.5 || gap(m, Q.GHT) < 0.6 ? 2 : 0, z = 0.04 + hash(j, i) * (road < 0.5 ? 0.17 : 0.08), built = !park && q > 0.2 && road > 0.17;
  TILES.push({ x, y, m, q, city: inCity, park, size: built ? 0.05 + q * 0.045 : 0, height: tower ? z * 3.4 + 0.12 : z * (0.6 + u * 2.3) + 0.02, tone: tower && q > 0.45 ? tower : u > 0.86 ? 1 : u < 0.1 ? 2 : u > 0.6 ? 3 : 0, tree: !built && (park || q < 0.2) && road > 0.14 });
}
const CARS = EDGES.flatMap((e, i) => { const km = lengthOf(LINE[e.id]); return Array.from({ length: Math.max(1, Math.round(km * 1.1)) }, (_, j) => ({ e, km, off: hash(i, j) * km, color: Math.floor(hash(j, i + 3) * 6), v: 0.12 + hash(i + 7, j) * 0.05 })); });

const DAY = { slab: '#f8f9ff', cell: ['#eceffd', '#f3f4ff', '#e6eafc'], park: '#c9eed8', road: '#c4cbf0', lane: '#ffffff', tone: [['#c6ccf4', '#a5ade8', '#b5bcee', '#d6daf9', '#ffffff'], ['#7f86f2', '#5f66dc', '#6d74e8', '#989df8', '#c3c7ff'], ['#6fc6f4', '#3fa3dc', '#55b4e8', '#93d6f9', '#d2effe'], ['#a5ade8', '#b5bcee', '#a5ade8', '#c6ccf4', '#d6daf9']], tree: ['#6bbd8e', '#8fd3ab'], ink: '#1d2147', card: '#ffffff', car: ['#4f55e0', '#ee5a5a', '#1aabf0', '#3a3f66', '#f2b13c', '#ffffff'] };
const NIGHT: typeof DAY = { slab: '#20244a', cell: ['#252a55', '#292e5c', '#22274f'], park: '#1f4a4a', road: '#3d4484', lane: '#8087cf', tone: [['#3a417c', '#2c3263', '#333970', '#454c8c', '#525aa0'], ['#666dea', '#474dba', '#555ccf', '#7b81f5', '#a9aeff'], ['#2f9fd8', '#1f79ab', '#278cc2', '#4db4e8', '#a5defa'], ['#2c3263', '#333970', '#2c3263', '#3a417c', '#454c8c']], tree: ['#235f52', '#2f7a68'], ink: '#eef0ff', card: '#1b1e3f', car: ['#ffe9a8', '#ff8a8a', '#8fdcff', '#ffffff', '#ffd27a', '#c9ccff'] };

interface Cam { x: number; y: number; d: number; yaw: number; tilt: number }
interface Box { l: number; r: number; t: number; b: number }
interface Hit { x: number; y: number; w: number; h: number; incident?: string; junction?: string; trip?: string }
interface Scene { g: CanvasRenderingContext2D; w: number; h: number; cam: Cam; box: Box; incidents: Incident[]; night: boolean; time: number; tile?: boolean; selected?: string; ping?: { x: number; y: number; at: number } | null; trips?: CityTrip[] }

function render(s: Scene): { hits: Hit[]; toGround(x: number, y: number): P2 } {
  const { g, w, h, cam: c, box, time } = s, P = s.night ? NIGHT : DAY, cx = box.l + (w - box.l - box.r) / 2, cy = box.t + (h - box.t - box.b) * (s.tile ? 0.56 : 0.52), F = Math.min(w - box.l - box.r, (h - box.t - box.b) * 1.15) * 1.32;
  const co = Math.cos(c.yaw), si = Math.sin(c.yaw), cp = Math.cos(c.tilt), sp = Math.sin(c.tilt);
  const pr = (x: number, y: number, z = 0): P3 => { x -= c.x; y -= c.y; const a = x * co - y * si, b = x * si + y * co, d = c.d + b * cp - z * sp; return [cx + (F * a) / d, cy - (F * (b * sp + z * cp)) / d, d]; };
  const poly = (ps: P3[], color: string) => { if (ps.some(p => p[2] < 0.25)) return; g.beginPath(); ps.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]))); g.closePath(); g.fillStyle = color; g.fill(); };
  const strip = (a: P2, b: P2, half: number, color: string, side = 0, z = 0) => { const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l, ny = dx / l, n = Math.max(1, Math.ceil(l / 0.8)); for (let i = 0; i < n; i++) { const p = (o: number, k: number) => pr(a[0] + dx * k + nx * (side + o), a[1] + dy * k + ny * (side + o), z); poly([p(-half, i / n), p(half, i / n), p(half, (i + 1) / n), p(-half, (i + 1) / n)], color); } };
  const solid = (base: P2[], z0: number, z1: number, colors: string[]) => { const lo = base.map(p => pr(p[0], p[1], z0)), hi = base.map(p => pr(p[0], p[1], z1)); for (let i = 0; i < 4; i++) { const j = (i + 1) % 4, A = lo[i], B = lo[j], D = hi[j]; if ((B[0] - A[0]) * (D[1] - A[1]) - (B[1] - A[1]) * (D[0] - A[0]) < 0) poly([A, B, D, hi[i]], colors[i]); } poly(hi, colors[4]); };
  /* Ground everywhere below the horizon, so the land never stops at the edge of the city. */
  if (!s.tile) { const top = cp > 0.01 ? Math.max(0, cy - (F * sp) / cp) : 0; if (top < h) { g.fillStyle = P.cell[1]; g.fillRect(0, top, w, h - top); } }
  poly(CITY.map(p => pr(p[0], p[1])), P.slab);
  const reach = s.tile ? 1.7 : c.d * 2.4, things: { d: number; draw(): void }[] = [];
  for (const t of TILES) {
    if (Math.abs(t.m[0] - c.x) > reach || Math.abs(t.m[1] - c.y) > reach) continue;
    const q = pr(t.m[0], t.m[1]);
    if (q[2] < 0.4 || q[0] < -60 || q[0] > w + 60 || q[1] < -60 || q[1] > h + 60) continue;
    const e = 0.02, { x, y } = t;
    /* Paving outside the city, or a few pixels wide, would not show: the ground below has nearly the same colour. */
    if (t.park || (t.city && (F * CELL) / q[2] > 7)) poly([pr(x + e, y + e), pr(x + CELL - e, y + e), pr(x + CELL - e, y + CELL - e), pr(x + e, y + CELL - e)], t.park ? P.park : P.cell[Math.floor(t.q * 3)]);
    /* Far away, a building is a few pixels wide: one block of colour instead of its sides and roof, one circle for a tree. */
    const far = (F * CELL) / q[2] < 16;
    if (t.size) { const [mx, my] = t.m, k = t.size; things.push({ d: q[2], draw: far ? () => { const top = pr(mx, my, t.height), half = (F * k) / q[2]; g.fillStyle = P.tone[t.tone][1]; g.fillRect(q[0] - half, top[1] - half * 0.5, half * 2, q[1] - top[1] + half * 0.5); g.fillStyle = P.tone[t.tone][4]; g.fillRect(q[0] - half, top[1] - half * 0.5, half * 2, half); } : () => solid([[mx - k, my - k], [mx + k, my - k], [mx + k, my + k], [mx - k, my + k]], 0, t.height, P.tone[t.tone]) }); }
    else if (t.tree) things.push({ d: q[2], draw: () => { const b = pr(t.m[0], t.m[1], 0.065), r = (F * 0.055) / q[2]; g.fillStyle = P.tree[0]; g.beginPath(); g.ellipse(b[0], b[1], r, r * 1.15, 0, 0, 7); g.fill(); if (far || !t.city) return; g.fillStyle = P.tree[1]; g.beginPath(); g.ellipse(b[0] - r * 0.2, b[1] - r * 0.3, r * 0.68, r * 0.72, 0, 0, 7); g.fill(); } });
  }
  for (const r of ROADS) r.l.slice(1).forEach((b, k) => strip(r.l[k], b, 0.115, P.road, 0, 0.002));
  for (const j of JUNCTIONS) poly(Array.from({ length: 12 }, (_, i) => pr(Q[j.id][0] + 0.19 * Math.cos(i * 0.5236), Q[j.id][1] + 0.19 * Math.sin(i * 0.5236), 0.003)), P.road);
  if (c.d < 13) for (const r of ROADS) for (const [a, b] of r.dashes) strip(a, b, 0.007, P.lane, 0, 0.004);
  const byEdge = new Map(s.incidents.map(i => [i.edgeId, i]));
  for (const i of s.incidents) for (let k = 1; k < i.path.length; k++) strip(flat(i.path[k - 1]), flat(i.path[k]), 0.045, STATUS_COLOR[i.status], 0.056, 0.006);
  for (const t of [...(s.trips ?? [])].sort((a, b) => Number(a.on) - Number(b.on))) for (let i = 1, km = 0; i < t.line.length; i++) { const a = flat(t.line[i - 1]), b = flat(t.line[i]); strip(a, b, t.on ? 0.1 : 0.06, '#ffffff', 0, 0.007); if (!t.on) { strip(a, b, 0.045, '#8e95bd', 0, 0.008); continue; }
    /* the same traffic colours as the 3D map */
    const l = gap(a, b) || 1, on = (d: number): P2 => [a[0] + (b[0] - a[0]) * (d - km) / l, a[1] + (b[1] - a[1]) * (d - km) / l];
    for (const p of trafficParts(t.traffic, km * 10, (km + l) * 10)) strip(on(p.a / 10), on(p.b / 10), 0.075, AHEAD_COLOR[p.level], 0, 0.008);
    km += l; }
  /* Traffic follows the published status: none on a closed road, slow on a busy one. */
  for (const v of CARS) {
    const i = byEdge.get(v.e.id), speed = i?.status === 'closed' ? 0 : i && (i.delayMinutes >= 3 || i.status === 'partial') ? 0.3 : 1;
    if (!speed) continue;
    const { p: on, dx, dy } = along(LINE[v.e.id], (v.off + time * v.v * speed) % v.km), x = on[0] - dy * 0.056, y = on[1] + dx * 0.056;
    if (Math.abs(x - c.x) > reach || Math.abs(y - c.y) > reach) continue;
    const q = pr(x, y);
    if (q[2] < 0.4 || q[0] < -20 || q[0] > w + 20) continue;
    const L = c.d > 12 ? 0.09 : 0.065, B = c.d > 12 ? 0.036 : 0.027, p = (m: number, n: number): P2 => [x + dx * m - dy * n, y + dy * m + dx * n], k = P.car[v.color];
    things.push({ d: q[2], draw: () => { solid([p(-L, -B), p(L, -B), p(L, B), p(-L, B)], 0.01, 0.05, [k, k, k, k, k]); if (c.d < 10) solid([p(-L * 0.55, -B * 0.8), p(L * 0.4, -B * 0.8), p(L * 0.4, B * 0.8), p(-L * 0.55, B * 0.8)], 0.05, 0.085, [P.ink, P.ink, P.ink, P.ink, P.card]); } });
  }
  things.sort((a, b) => b.d - a.d).forEach(t => t.draw());
  const hits: Hit[] = [];
  const toGround = (x: number, y: number): P2 => { const k = (cy - y) / F, b = (k * c.d) / (sp - k * cp), a = ((x - cx) / F) * (c.d + b * cp); return [c.x + a * co + b * si, c.y - a * si + b * co]; };
  if (s.tile) return { hits, toGround };

  const ring = (x: number, y: number, r: number, color: string) => { g.beginPath(); for (let i = 0; i <= 28; i++) { const p = pr(x + r * Math.cos(i * 0.2244), y + r * Math.sin(i * 0.2244), 0.01); if (i) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]); } g.strokeStyle = color; g.lineWidth = 3; g.stroke(); };
  const pill = (x: number, y: number, text: string, bg: string, ink: string) => { g.font = '700 14px "Figtree Variable", sans-serif'; const pw = g.measureText(text).width + 18; g.fillStyle = bg; g.beginPath(); g.roundRect(x - pw / 2, y - 13, pw, 26, 13); g.fill(); g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, x, y + 1); return pw; };
  if (s.ping) { const f = (performance.now() - s.ping.at) / 900; for (const k of [0, 0.22]) if (f - k > 0 && f < 1) ring(s.ping.x, s.ping.y, (f - k) * c.d * 0.11, `rgba(79,85,224,${1 - f})`); }
  const pins: [number, () => void][] = [];
  for (const i of s.incidents) {
    const m = middle(i), a = pr(m[0], m[1]), b = pr(m[0], m[1], c.d * 0.065), on = i.id === s.selected, r = on ? 17 : 12, color = STATUS_COLOR[i.status];
    if (a[2] < 0.4) continue;
    if (i.needsReview || on) { const f = calm() ? 0.5 : (performance.now() / 1500) % 1; g.globalAlpha = 1 - f; ring(m[0], m[1], 0.1 + f * c.d * 0.035, color); g.globalAlpha = 1; }
    const beam = g.createLinearGradient(0, a[1], 0, b[1]); beam.addColorStop(0, color); beam.addColorStop(1, `${color}33`); g.fillStyle = beam; g.fillRect(a[0] - 3, b[1], 6, a[1] - b[1]);
    const y = b[1] - r * 0.7;
    pins.push([b[2], () => {
      g.fillStyle = '#fff'; g.beginPath(); g.arc(b[0], y, r, 0, 7); g.fill(); g.fillStyle = color; g.beginPath(); g.arc(b[0], y, r * 0.86, 0, 7); g.fill();
      g.strokeStyle = g.fillStyle = '#fff'; g.lineWidth = r * 0.2; g.lineCap = 'round'; g.beginPath();
      if (i.status === 'closed') { g.moveTo(b[0] - r * 0.45, y); g.lineTo(b[0] + r * 0.45, y); g.stroke(); }
      else if (i.status === 'open') { g.moveTo(b[0] - r * 0.38, y); g.lineTo(b[0] - r * 0.08, y + r * 0.3); g.lineTo(b[0] + r * 0.42, y - r * 0.3); g.stroke(); }
      else { g.font = `800 ${r * 1.25}px "Figtree Variable", sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(i.status === 'partial' ? '!' : '?', b[0], y + r * 0.08); }
      g.lineCap = 'butt'; if (on) pill(b[0], y - r * 1.8 - 6, i.id, '#4f55e0', '#fff');
    }]);
    hits.push({ x: b[0], y, w: 26, h: 26, incident: i.id });
  }
  for (const t of s.trips ?? []) {
    const goal = t.on ? pr(...flat(t.to), c.d * 0.06) : null, foot = pr(...flat(t.to));
    if (goal && goal[2] > 0.4) pins.push([goal[2], () => { g.fillStyle = '#d93636'; g.fillRect(foot[0] - 3, goal[1], 6, foot[1] - goal[1]); g.fillStyle = '#fff'; g.beginPath(); g.arc(goal[0], goal[1], 19, 0, 7); g.fill(); g.fillStyle = '#d93636'; g.beginPath(); g.arc(goal[0], goal[1], 16, 0, 7); g.fill(); g.fillStyle = '#fff'; g.fillRect(goal[0] - 2.5, goal[1] - 9, 5, 18); g.fillRect(goal[0] - 9, goal[1] - 2.5, 18, 5); }]);
    if (!t.at) continue;
    const m = flat(t.at), p = pr(m[0], m[1], 0.05), r = t.on ? 24 : 17;
    if (p[2] < 0.4) continue;
    if (t.on) { const f = calm() ? 0.5 : (performance.now() / 1500) % 1; g.globalAlpha = 1 - f; ring(m[0], m[1], 0.12 + f * c.d * 0.04, '#4f55e0'); g.globalAlpha = 1; }
    pins.push([p[2] - 1, () => { const k = r / 24, X = p[0], Y = p[1]; g.fillStyle = '#fff'; g.beginPath(); g.arc(X, Y, r, 0, 7); g.fill(); g.fillStyle = t.urgent ? '#b82626' : '#4a50d9'; g.beginPath(); g.arc(X, Y, r - 3, 0, 7); g.fill(); g.fillStyle = '#fff'; g.fillRect(X - 12 * k, Y - 8 * k, 15 * k, 14 * k); g.fillRect(X + 3 * k, Y - 3 * k, 9 * k, 9 * k); g.fillStyle = '#d93636'; g.fillRect(X - 5.7 * k, Y - 5.500 * k, 2.500 * k, 8 * k); g.fillRect(X - 8.500 * k, Y - 2.700 * k, 8 * k, 2.500 * k); g.fillStyle = '#1d2147'; for (const x of [-7, 7]) { g.beginPath(); g.arc(X + x * k, Y + 7 * k, 3 * k, 0, 7); g.fill(); } pill(X, Y - r - 17, t.label, t.on ? '#4f55e0' : P.card, t.on ? '#fff' : P.ink); }]);
    hits.push({ x: p[0], y: p[1] - 10, w: 30, h: 38, trip: t.id });
  }
  const main = ['CYB', 'IFF', 'RAJ', 'SUB', 'MCC'], used = hits.map(k => [k.x - 24, k.y - (k.incident === s.selected ? 56 : 20), k.x + 24, k.y + 20]);
  for (const j of [...JUNCTIONS].sort((a, b) => Number(main.includes(b.id)) - Number(main.includes(a.id)))) {
    if (c.d > 10 && !main.includes(j.id)) continue;
    const p = pr(Q[j.id][0], Q[j.id][1], 0.02), y = p[1] - 22;
    if (p[2] < 0.4 || p[0] < box.l + 50 || p[0] > w - box.r - 50 || p[1] < box.t + 20 || p[1] > h - box.b - 10) continue;
    g.font = '700 14px "Figtree Variable", sans-serif';
    const half = g.measureText(j.name).width / 2 + 11, q = [p[0] - half, y - 14, p[0] + half, y + 14];
    if (used.some(u => q[0] < u[2] && q[2] > u[0] && q[1] < u[3] && q[3] > u[1])) continue;
    used.push(q); pill(p[0], y, j.name, P.card, P.ink); hits.push({ x: p[0], y, w: half, h: 16, junction: j.id });
  }
  pins.sort((a, b) => b[0] - a[0]).forEach(p => p[1]());
  return { hits, toGround };
}
function size(cv: HTMLCanvasElement) { const r = Math.min(2, devicePixelRatio || 1), w = cv.clientWidth, h = cv.clientHeight; if (cv.width !== Math.round(w * r) || cv.height !== Math.round(h * r)) { cv.width = Math.round(w * r); cv.height = Math.round(h * r); } const g = cv.getContext('2d')!; g.setTransform(r, 0, 0, r, 0, 0); return { g, w, h }; }
const YAW: Record<string, number> = { IFF: 0.9, RAJ: 2.3, SUB: -0.7 };
export function drawTile(cv: HTMLCanvasElement, id: string, incidents: Incident[], night: boolean) { const { g, w, h } = size(cv); if (!w) return; g.fillStyle = (night ? NIGHT : DAY).cell[2]; g.fillRect(0, 0, w, h); render({ g, w, h, incidents, night, time: calm() ? 0 : performance.now() / 1000, tile: true, box: { l: 0, r: 0, t: 0, b: 0 }, cam: { x: Q[id][0], y: Q[id][1], d: 1.75, yaw: YAW[id] ?? 0.4, tilt: 0.62 } }); }

const HOME: Cam = { x: -0.15, y: -0.1, d: 15.5, yaw: 0.62, tilt: 0.7 };
export class ModelCity implements CityEngine {
  private cv = document.createElement('canvas'); private cam: Cam = { ...HOME, d: 24, yaw: 0.1 }; private aim: Cam = { ...HOME }; private incidents: Incident[] = []; private selected = ''; private night = false; private top = false; private touched = false; private raf = 0; private last = 0; private time = 0;
  private hits: Hit[] = []; private toGround: (x: number, y: number) => P2 = () => [0, 0]; private ping: Scene['ping'] = null; private drag: P2 | null = null; private moved = false; private off = new AbortController();
  constructor(el: HTMLElement, private onSelect: (id: string) => void, private still = false) {
    this.cv.className = 'model'; el.append(this.cv);
    if (still) Object.assign(this.aim, { d: 9, tilt: 0.55 });
    else {
      const o = { signal: this.off.signal };
      this.cv.addEventListener('wheel', e => { const d = Math.max(2.6, Math.min(24, this.aim.d * Math.exp(Math.max(-120, Math.min(120, e.deltaY)) * 0.0022))); if (Math.abs(d - this.aim.d) < 0.01) return; e.preventDefault(); this.touched = true; this.aim.d = d; if (!this.top) this.aim.tilt = 0.5 + Math.min(1, (d - 2.6) / 16) * 0.38; }, { ...o, passive: false });
      this.cv.addEventListener('pointerdown', e => { this.moved = false; this.drag = [e.clientX, e.clientY]; this.cv.setPointerCapture(e.pointerId); }, o);
      this.cv.addEventListener('pointermove', e => { if (!this.drag) return; const dx = e.clientX - this.drag[0], dy = e.clientY - this.drag[1]; if (!this.moved && Math.hypot(dx, dy) < 6) return; this.moved = this.touched = true; this.drag = [e.clientX, e.clientY]; this.aim.yaw += dx * 0.007; if (!this.top) this.aim.tilt = Math.max(0.36, Math.min(1.35, this.aim.tilt + dy * 0.005)); }, o);
      for (const t of ['pointerup', 'pointercancel'] as const) this.cv.addEventListener(t, () => { this.drag = null; }, o);
      this.cv.addEventListener('click', e => { if (this.moved) return; const r = this.cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, g = this.toGround(x, y); this.ping = { x: g[0], y: g[1], at: performance.now() }; const h = this.hits.find(k => Math.abs(k.x - x) < k.w && Math.abs(k.y - y) < k.h); if (h?.incident) { this.onSelect(h.incident); const i = this.incidents.find(k => k.id === h.incident); if (i) this.fly(middle(i)); } else if (h?.trip) this.pickTrip(h.trip); else if (h?.junction) this.focus(junction(h.junction).position); }, o);
    }
    const loop = (t: number) => { this.raf = requestAnimationFrame(loop); if (t - this.last < 30 || document.hidden || !this.cv.clientWidth) return; const dt = Math.min(0.1, (t - this.last) / 1000), quiet = calm(); this.last = t; if (!quiet) this.time += dt; if (!this.touched && !quiet && !this.top) this.aim.yaw += dt * 0.025; const k = quiet ? 1 : 1 - Math.pow(0.02, dt); for (const q of ['x', 'y', 'd', 'yaw', 'tilt'] as const) this.cam[q] += (this.aim[q] - this.cam[q]) * k; this.draw(); };
    this.raf = requestAnimationFrame(loop);
  }
  private draw() { const { g, w, h } = size(this.cv), wide = innerWidth >= 900; g.clearRect(0, 0, w, h); const r = render({ g, w, h, cam: this.cam, night: this.night, incidents: this.incidents, selected: this.selected, trips: this.trips, time: this.time, ping: this.ping, box: this.still ? { l: 0, r: 0, t: 0, b: 0 } : wide ? { l: 300, r: 370, t: 66, b: 70 } : { l: 0, r: 0, t: 60, b: 10 } }); this.hits = r.hits; this.toGround = r.toGround; }
  private fly(p: P2) { this.touched = true; Object.assign(this.aim, { x: p[0], y: p[1], d: 5.2 }); if (!this.top) this.aim.tilt = 0.62; }
  setData(i: Incident[], s: string) { this.incidents = i; this.selected = s; }
  private trips: CityTrip[] = []; private pickTrip: (id: string) => void = () => {};
  setTrips(t: CityTrip[], onPick: (id: string) => void) { this.trips = t; this.pickTrip = onPick; }
  setNight(n: boolean) { this.night = n; }
  setView(v: '3d' | 'top') { const top = v === 'top'; if (top === this.top) return; this.top = top; Object.assign(this.aim, HOME, top ? { tilt: 1.54, yaw: 0, d: 18 } : {}); }
  focus(p: LngLat) { this.fly(flat(p)); }
  move(m: Move) { this.touched = true; if (m === 'in') this.aim.d = Math.max(2.6, this.aim.d * 0.68); else if (m === 'out') this.aim.d = Math.min(24, this.aim.d / 0.68); else if (m === 'turn') this.aim.yaw += Math.PI / 4; else Object.assign(this.aim, HOME, this.top ? { tilt: 1.54, yaw: 0 } : {}); }
  destroy() { cancelAnimationFrame(this.raf); this.off.abort(); this.cv.remove(); }
}
