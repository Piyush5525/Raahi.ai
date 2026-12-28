/** The names on our own map: which pieces of road belong together, and where on the screen a name fits. Only names that OpenStreetMap has. */
export interface Named { text: string; /** 0 is the most important kind of road. */ rank: number; line: Float64Array; box: [number, number, number, number]; sign: boolean }
export interface Piece { line: Float64Array; kind: string; name: string; ref: string }
const RANK: Record<string, number> = { motorway: 0, trunk: 0, primary: 1, secondary: 2, tertiary: 3 };
/** Words that say what a piece of road is, not what it is called. */
const NO_NAME = /^(flyover|underpass|service road|exit|entry|u-?turn|road)$/i;
/** "NH48" is written NH 48. Only numbers of national and state highways. */
export const roadNumber = (ref: string) => { const m = /^(NH|SH)[\s-]*(\d+[A-Z]*)/i.exec(ref.trim()); return m ? `${m[1].toUpperCase()} ${m[2].toUpperCase()}` : ''; };

/** Joins the pieces of each road that follow each other, so that a long name finds a long line. */
export function chains(pieces: Piece[]): Named[] {
  const out: Named[] = [], groups = new Map<string, Piece[]>();
  for (const p of pieces) { if (p.name && !NO_NAME.test(p.name)) (groups.get(`n${p.name}`) ?? groups.set(`n${p.name}`, []).get(`n${p.name}`)!).push(p); const r = roadNumber(p.ref); if (r) (groups.get(`r${r}`) ?? groups.set(`r${r}`, []).get(`r${r}`)!).push(p); }
  for (const [key, all] of groups) {
    const at = new Map<string, number[]>(), used = new Uint8Array(all.length), tip = (l: Float64Array, end: boolean) => (end ? `${l[l.length - 2]},${l[l.length - 1]}` : `${l[0]},${l[1]}`);
    all.forEach((p, i) => { for (const e of [false, true]) { const k = tip(p.line, e); (at.get(k) ?? at.set(k, []).get(k)!).push(i); } });
    const heading = (l: number[]) => Math.atan2(l[l.length - 1] - l[l.length - 3], l[l.length - 2] - l[l.length - 4]);
    all.forEach((p, i) => {
      if (used[i]) return; used[i] = 1; let pts = [...p.line], rank = RANK[p.kind] ?? 4;
      for (let turn = 0; turn < 2; turn++) {
        for (;;) {
          const k = `${pts[pts.length - 2]},${pts[pts.length - 1]}`, h = heading(pts); let best = -1, line: number[] = [], least = 0.9;
          for (const j of at.get(k) ?? []) { if (used[j]) continue; const l = [...all[j].line], f = `${l[0]},${l[1]}` === k ? l : flip(l), bend = Math.abs(((Math.atan2(f[3] - f[1], f[2] - f[0]) - h + 3 * Math.PI) % (2 * Math.PI)) - Math.PI); if (bend < least) { least = bend; best = j; line = f; } }
          if (best < 0) break; used[best] = 1; rank = Math.min(rank, RANK[all[best].kind] ?? 4); for (let n = 2; n < line.length; n++) pts.push(line[n]);
        }
        pts = flip(pts);
      }
      const box: Named['box'] = [9, 9, -9, -9]; for (let n = 0; n < pts.length; n += 2) { box[0] = Math.min(box[0], pts[n]); box[1] = Math.min(box[1], pts[n + 1]); box[2] = Math.max(box[2], pts[n]); box[3] = Math.max(box[3], pts[n + 1]); }
      out.push({ text: key.slice(1), sign: key[0] === 'r', rank, line: Float64Array.from(pts), box });
    });
  }
  const long = (n: Named) => Math.hypot(n.box[2] - n.box[0], n.box[3] - n.box[1]);
  return out.sort((a, b) => a.rank - b.rank || long(b) - long(a));
}
const flip = (l: number[]) => { const o: number[] = []; for (let n = l.length - 2; n >= 0; n -= 2) o.push(l[n], l[n + 1]); return o; };

/** Which parts of the screen are taken, in squares of 6 pixels. 1: the chosen route, which a name should not hide; 9: something that must stay readable. */
export class Room {
  private n: number; private m: number; private a: Uint8Array;
  constructor(private w: number, private h: number, private q = 6) { this.n = Math.ceil(w / q) + 1; this.m = Math.ceil(h / q) + 1; this.a = new Uint8Array(this.n * this.m); }
  private each(x0: number, y0: number, x1: number, y1: number, f: (i: number) => void) { const q = this.q, a = Math.max(0, Math.floor(x0 / q)), b = Math.min(this.n - 1, Math.floor(x1 / q)), c = Math.max(0, Math.floor(y0 / q)), d = Math.min(this.m - 1, Math.floor(y1 / q)); for (let y = c; y <= d; y++) for (let x = a; x <= b; x++) f(y * this.n + x); }
  take(x0: number, y0: number, x1: number, y1: number, weight = 9) { this.each(x0, y0, x1, y1, i => { this.a[i] = Math.max(this.a[i], weight); }); }
  /** How much a box would hide. Outside the screen counts as much as hiding something. */
  cost(x0: number, y0: number, x1: number, y1: number) { let s = 0; this.each(x0, y0, x1, y1, i => { s += this.a[i]; }); return s + (x0 < 3 || y0 < 3 || x1 > this.w - 3 || y1 > this.h - 3 ? 500 : 0); }
}

/** Where a text of this width fits along a line: the middle and the angle of the first straight, free stretch, from the middle of the line outwards. */
export function alongLine(p: number[], width: number, high: number, room: Room, shifts: number[], /** A sign stands upright: half its width and half its height must be free. */ sign?: [number, number]): { x: number; y: number; angle: number } | null {
  const run = [0]; for (let i = 2; i < p.length; i += 2) run.push(run[run.length - 1] + Math.hypot(p[i] - p[i - 2], p[i + 1] - p[i - 1]));
  const total = run[run.length - 1]; if (total < width) return null;
  const point = (d: number): [number, number] => { let lo = 0, hi = run.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (run[m] <= d) lo = m; else hi = m; } const t = run[hi] > run[lo] ? (d - run[lo]) / (run[hi] - run[lo]) : 0; return [p[2 * lo] + (p[2 * hi] - p[2 * lo]) * t, p[2 * lo + 1] + (p[2 * hi + 1] - p[2 * lo + 1]) * t]; };
  const mid = (total - width) / 2, tries = Math.min(12, Math.ceil(mid / 40));
  for (let n = 0; n <= 2 * tries; n++) {
    const start = mid + (n % 2 ? 1 : -1) * Math.ceil(n / 2) * (tries ? mid / tries : 0), a = point(start), b = point(start + width), c = point(start + width / 2), chord = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (chord < width * 0.97 || Math.hypot(c[0] - (a[0] + b[0]) / 2, c[1] - (a[1] + b[1]) / 2) > 4) continue;
    let angle = Math.atan2(b[1] - a[1], b[0] - a[0]); if (angle > Math.PI / 2) angle -= Math.PI; else if (angle <= -Math.PI / 2) angle += Math.PI;
    const cos = Math.cos(angle), sin = Math.sin(angle), steps = Math.max(1, Math.ceil(width / high)), r = high / 2;
    for (const s of shifts) {
      const x = (a[0] + b[0]) / 2 - sin * s, y = (a[1] + b[1]) / 2 + cos * s, boxes = Array.from({ length: steps + 1 }, (_, i) => { const d = (i / steps - 0.5) * width; return [x + cos * d, y + sin * d]; });
      if (sign) { if (room.cost(x - sign[0], y - sign[1], x + sign[0], y + sign[1])) continue; room.take(x - sign[0] - 3, y - sign[1] - 3, x + sign[0] + 3, y + sign[1] + 3); return { x, y, angle: 0 }; }
      if (boxes.every(([u, v]) => !room.cost(u - r, v - r, u + r, v + r))) { for (const [u, v] of boxes) room.take(u - r - 2, v - r - 2, u + r + 2, v + r + 2); return { x, y, angle }; }
    }
  }
  return null;
}
