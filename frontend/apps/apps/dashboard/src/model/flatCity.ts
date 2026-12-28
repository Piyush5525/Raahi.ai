import { lineLength, pointAt, type Geo, type LngLat } from '@raahi/shared';
import { covered, EMPTY, HOME, LINE_COLOR, STATUS_COLOR, type Camera, type MapEngine, type Move, type Scene } from './engine';
import { obstacles } from './labels';

const SIZE: Record<string, [number, number]> = { motorway: [5, 0], trunk: [5, 0], primary: [4, 0], secondary: [3, 0], tertiary: [2, 0], unclassified: [1.2, 13], residential: [1, 13.5], living_street: [1, 14], service: [0.8, 15], road: [1, 14] };
interface Road { line: Float64Array; box: [number, number, number, number]; kind: string; name: string }
const X = (lng: number) => (lng + 180) / 360, Y = (lat: number) => { const s = Math.sin((lat * Math.PI) / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };

/** A plain flat map of our own OpenStreetMap roads. For the driver, and for a computer that cannot draw 3D. Uses no map service. */
export class FlatCity implements MapEngine {
  private c = document.createElement('canvas'); private s: Scene = EMPTY; private roads: Road[] = []; private night = false; private at = { x: 0, y: 0, zoom: HOME.zoom }; private frame = 0; private watch: ResizeObserver;
  private held = new Map<number, { x: number; y: number }>(); private moved = 0; private note: HTMLElement;
  constructor(private el: HTMLElement, roads: Promise<Geo>, start: Camera = HOME) {
    this.look(start);
    this.c.className = 'flat'; this.c.tabIndex = 0; this.c.setAttribute('aria-label', 'Flat road map. Arrow keys move it, plus and minus zoom.'); el.append(this.c);
    this.note = document.createElement('p'); this.note.className = 'credit'; this.note.innerHTML = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>'; el.append(this.note);
    this.watch = new ResizeObserver(() => { this.clear = null; this.draw(); }); this.watch.observe(el);
    this.c.addEventListener('wheel', e => { e.preventDefault(); this.zoom(e.deltaY < 0 ? 0.3 : -0.3, e.offsetX, e.offsetY); }, { passive: false });
    this.c.addEventListener('pointerdown', e => { this.c.setPointerCapture(e.pointerId); this.held.set(e.pointerId, { x: e.offsetX, y: e.offsetY }); if (this.held.size === 1) this.moved = 0; });
    this.c.addEventListener('pointermove', e => this.drag(e));
    for (const n of ['pointerup', 'pointercancel'] as const) this.c.addEventListener(n, e => { if (this.held.delete(e.pointerId) && n === 'pointerup' && this.moved < 5) this.click(e.offsetX, e.offsetY); });
    this.c.addEventListener('keydown', e => { const k = { ArrowLeft: [-60, 0], ArrowRight: [60, 0], ArrowUp: [0, -60], ArrowDown: [0, 60] }[e.key]; if (k) { e.preventDefault(); this.shift(k[0], k[1]); } else if (e.key === '+' || e.key === '=') this.zoom(0.5); else if (e.key === '-') this.zoom(-0.5); });
    roads.then(g => { this.roads = g.features.flatMap(f => { const p = f.properties as { kind: string; name: string }; return ((f.geometry.type === "LineString" ? [f.geometry.coordinates] : f.geometry.type === "MultiLineString" ? f.geometry.coordinates : []) as LngLat[][]).map(l => this.road(l, p.kind, p.name)); }); this.draw(); }).catch(() => {});
  }
  private road(l: LngLat[], kind: string, name: string): Road { const line = new Float64Array(l.length * 2), box: Road['box'] = [9, 9, -9, -9]; l.forEach((p, i) => { const x = X(p[0]), y = Y(p[1]); line[2 * i] = x; line[2 * i + 1] = y; box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y); }); return { line, box, kind, name }; }
  private get k() { return 512 * 2 ** this.at.zoom; }
  /** The middle of the free part of the map, clear of the cards. Fixed until the layout changes, so that the map does not jump. */
  private get middle() { const w = this.el.clientWidth, h = this.el.clientHeight, c = (this.clear ??= covered()); return { x: c.left + (w - c.left - c.right) / 2, y: c.top + (h - c.top - c.bottom) / 2 }; }
  private clear: ReturnType<typeof covered> | null = null;
  camera() { return { center: [this.at.x * 360 - 180, (Math.atan(Math.sinh(Math.PI * (1 - 2 * this.at.y))) * 180) / Math.PI] as LngLat, zoom: this.at.zoom }; }
  look(c: Camera) { this.at = { x: X(c.center[0]), y: Y(c.center[1]), zoom: c.zoom }; this.draw(); }
  private px(p: LngLat) { const m = this.middle; return { x: (X(p[0]) - this.at.x) * this.k + m.x, y: (Y(p[1]) - this.at.y) * this.k + m.y }; }
  private place(x: number, y: number): LngLat { const m = this.middle, wx = (x - m.x) / this.k + this.at.x, wy = (y - m.y) / this.k + this.at.y; return [wx * 360 - 180, (Math.atan(Math.sinh(Math.PI * (1 - 2 * wy))) * 180) / Math.PI]; }
  private shift(dx: number, dy: number) { this.at.x += dx / this.k; this.at.y += dy / this.k; this.draw(); }
  private zoom(by: number, x = this.middle.x, y = this.middle.y) { const m = this.middle, wx = (x - m.x) / this.k + this.at.x, wy = (y - m.y) / this.k + this.at.y; this.at.zoom = Math.min(18, Math.max(10, this.at.zoom + by)); this.at.x = wx - (x - m.x) / this.k; this.at.y = wy - (y - m.y) / this.k; this.draw(); }
  private drag(e: PointerEvent) {
    const old = this.held.get(e.pointerId); if (!old) return;
    const now = { x: e.offsetX, y: e.offsetY }, other = [...this.held].find(([id]) => id !== e.pointerId)?.[1];
    if (other) { const d = (p: { x: number; y: number }) => Math.max(20, Math.hypot(p.x - other.x, p.y - other.y)); this.zoom(Math.log2(d(now) / d(old)), (now.x + other.x) / 2, (now.y + other.y) / 2); this.moved += 9; }
    else { this.moved += Math.hypot(now.x - old.x, now.y - old.y); this.shift(old.x - now.x, old.y - now.y); }
    this.held.set(e.pointerId, now);
  }
  private click(x: number, y: number) {
    const near = (p: LngLat) => { const q = this.px(p); return Math.hypot(q.x - x, q.y - y) < 24; };
    const h = this.s.hospitals.find(v => near(v.at)), i = this.s.incidents.find(v => near(v.path[0])), t = this.s.trips.find(v => v.at && near(v.at));
    if (t) this.s.onPick('trip', t.id); else if (i) this.s.onPick('incident', i.id); else if (h) this.s.onPick('hospital', h.id); else this.s.onPlace(this.place(x, y));
  }
  private draw() { cancelAnimationFrame(this.frame); this.frame = requestAnimationFrame(() => this.paint()); }
  private paint() {
    const w = this.el.clientWidth, h = this.el.clientHeight, r = devicePixelRatio || 1, g = this.c.getContext('2d'); if (!g || !w) return;
    if (this.c.width !== Math.round(w * r) || this.c.height !== Math.round(h * r)) { this.c.width = Math.round(w * r); this.c.height = Math.round(h * r); }
    g.setTransform(r, 0, 0, r, 0, 0); g.fillStyle = this.night ? '#14173a' : '#eceefc'; g.fillRect(0, 0, w, h); g.lineCap = g.lineJoin = 'round';
    const k = this.k, m = this.middle, z = this.at.zoom, ox = m.x - this.at.x * k, oy = m.y - this.at.y * k, wide = Math.max(0.6, 2 ** ((z - 13.5) * 0.7));
    const seen = this.roads.filter(o => (SIZE[o.kind]?.[1] ?? 14) <= z && o.box[2] * k + ox > 0 && o.box[0] * k + ox < w && o.box[3] * k + oy > 0 && o.box[1] * k + oy < h);
    for (const kind of Object.keys(SIZE).reverse()) { const all = seen.filter(o => o.kind === kind); if (!all.length) continue; g.beginPath(); for (const o of all) { g.moveTo(o.line[0] * k + ox, o.line[1] * k + oy); for (let i = 2; i < o.line.length; i += 2) g.lineTo(o.line[i] * k + ox, o.line[i + 1] * k + oy); } g.lineWidth = SIZE[kind][0] * wide; g.strokeStyle = this.night ? (SIZE[kind][0] > 3 ? '#5b62a8' : '#363b70') : SIZE[kind][0] > 3 ? '#f3cf8a' : '#ffffff'; g.stroke(); }
    const stroke = (l: LngLat[], colour: string, width: number, dash: number[] = []) => { if (l.length < 2) return; g.beginPath(); l.forEach((p, i) => { const q = this.px(p); if (i) g.lineTo(q.x, q.y); else g.moveTo(q.x, q.y); }); g.setLineDash(dash); g.strokeStyle = colour; g.lineWidth = width; g.stroke(); g.setLineDash([]); };
    for (const t of [...this.s.trips].sort((a, b) => Number(a.on) - Number(b.on))) { stroke(t.line, '#fff', t.on ? 11 : 6); stroke(t.line, t.on ? '#0fa968' : '#8e95bd', t.on ? 7 : 4); }
    for (const tone of ['other', 'main', 'slow', 'mark', 'seg', 'closed'] as const) for (const l of this.s.lines) if (l.tone === tone) { if (tone !== 'seg') stroke(l.line, '#fff', tone === 'other' ? 7 : 12); stroke(l.line, l.color ?? LINE_COLOR[tone], tone === 'other' ? 4 : tone === 'seg' ? 4 : 8); if (tone === 'closed') stroke(l.line, '#fff', 3, [4, 6]); }
    for (const i of this.s.incidents) stroke(i.path, STATUS_COLOR[i.status], 6);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    const from = this.el.getBoundingClientRect(), taken: [number, number, number, number][] = obstacles().map(o => [o.left - from.left, o.top - from.top, o.right - from.left, o.bottom - from.top]), free = (x: number, y: number, a: number, b: number) => { if (taken.some(t => x < t[2] && a > t[0] && y < t[3] && b > t[1])) return false; taken.push([x, y, a, b]); return true; };
    const words = (text: string, x: number, y: number, size: number, must = false): boolean => { g.font = `600 ${size}px "Figtree Variable", "Segoe UI", sans-serif`; const half = g.measureText(text).width / 2 + 3; if (x - half < 2 || x + half > w - 2) { if (!must) return false; x = Math.min(w - half - 4, Math.max(half + 4, x)); } if (!free(x - half, y - size, x + half, y + size) && !must) return false; g.lineWidth = 4; g.strokeStyle = this.night ? '#14173a' : '#fff'; g.strokeText(text, x, y); g.fillStyle = this.night ? '#eef0ff' : '#1d2147'; g.fillText(text, x, y); return true; };
    const dot = (p: LngLat, size: number, colour: string, sign: string) => { const q = this.px(p); g.beginPath(); g.arc(q.x, q.y, size, 0, 7); g.fillStyle = colour; g.fill(); g.lineWidth = 3; g.strokeStyle = '#fff'; g.stroke(); if (colour === '#4f55e0') { g.beginPath(); g.arc(q.x, q.y, size + 5, 0, 7); g.strokeStyle = colour; g.stroke(); } g.fillStyle = '#fff'; g.font = `700 ${size}px "Figtree Variable", sans-serif`; g.fillText(sign, q.x, q.y + 1); free(q.x - size, q.y - size, q.x + size, q.y + size); return q; };
    for (const v of this.s.incidents) dot(lineLength(v.path) > 0 ? pointAt(v.path, lineLength(v.path) * 0.4) : v.path[0], v.id === this.s.selected ? 15 : 11, STATUS_COLOR[v.status], '!');
    const tone = { plain: ['#d93636', 'H'], on: ['#4f55e0', 'H'], from: ['#0b7a49', 'A'], to: ['#d93636', 'B'] } as const;
    const marks = [...this.s.hospitals].sort((a, b) => Number(a.tone !== 'plain') - Number(b.tone !== 'plain')).map(v => ({ v, q: dot(v.at, v.tone === 'plain' ? 12 : 16, tone[v.tone][0], tone[v.tone][1]) }));
    g.font = '600 13px "Figtree Variable", "Segoe UI", sans-serif';
    for (const { v, q } of [...marks].sort((a, b) => Number(a.v.tone === 'plain') - Number(b.v.tone === 'plain'))) { const side = g.measureText(v.name).width / 2 + 24; if (![[0, 28], [0, -28], [side, 0], [-side, 0]].some(([x, y]) => words(v.name, q.x + x, q.y + y, 13)) && v.tone !== 'plain') words(v.name, q.x, q.y + 28, 13, true); }
    if (this.s.pin) dot(this.s.pin, 10, '#d93636', '+');
    for (const t of this.s.trips) if (t.at) this.car(g, t.at, t.on ? 18 : 14, t.urgent ? '#b82626' : '#4a50d9', 1);
    if (this.s.car) this.car(g, this.s.car.at, 19, '#4a50d9', this.s.car.lost ? 0.45 : 1);
    if (z > 13.6) { const names = new Set<string>(); for (const o of seen) { if (!o.name || names.has(o.name) || o.line.length < 6) continue; const i = 2 * Math.floor(o.line.length / 4), x = o.line[i] * k + ox, y = o.line[i + 1] * k + oy; if (x > 0 && x < w && y > 0 && y < h) { names.add(o.name); words(o.name, x, y, 12); } } }
  }
  private car(g: CanvasRenderingContext2D, p: LngLat, size: number, colour: string, alpha: number) { const q = this.px(p); g.globalAlpha = alpha; g.beginPath(); g.arc(q.x, q.y, size, 0, 7); g.fillStyle = colour; g.fill(); g.lineWidth = 3; g.strokeStyle = '#fff'; g.stroke(); g.fillStyle = '#fff'; g.fillRect(q.x - size * 0.55, q.y - size * 0.35, size * 1.1, size * 0.7); g.fillStyle = '#d93636'; g.fillRect(q.x - 1.5, q.y - size * 0.25, 3, size * 0.5); g.fillRect(q.x - size * 0.25, q.y - 1.5, size * 0.5, 3); g.globalAlpha = 1; }
  setScene(s: Scene) { const was = this.s.traffic; this.s = s; if (s.follow && s.car && !s.car.lost) { this.at.x = X(s.car.at[0]); this.at.y = Y(s.car.at[1]); this.at.zoom = Math.max(this.at.zoom, 14.8); } if (s.traffic && !was) s.onTraffic({ state: 'failed', at: Date.now() }); this.draw(); }
  setNight(n: boolean) { this.night = n; this.draw(); }
  setView() { /* there is only one */ }
  focus(p: LngLat, zoom = 15.6) { this.clear = null; this.at = { x: X(p[0]), y: Y(p[1]), zoom }; this.draw(); }
  fit(points: LngLat[]) {
    if (!points.length) return; if (points.length < 2) return this.focus(points[0]);
    const xs = points.map(p => X(p[0])), ys = points.map(p => Y(p[1])), a = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)], c = (this.clear = covered()), w = this.el.clientWidth - c.left - c.right, h = this.el.clientHeight - c.top - c.bottom;
    this.at = { x: (a[0] + a[1]) / 2, y: (a[2] + a[3]) / 2, zoom: Math.min(16, Math.log2(Math.min(Math.max(80, w) / Math.max(1e-9, a[1] - a[0]), Math.max(80, h) / Math.max(1e-9, a[3] - a[2])) / 512)) }; this.draw();
  }
  move(m: Move) { if (m === 'in') this.zoom(0.7); else if (m === 'out') this.zoom(-0.7); else if (m === 'home') this.look(HOME); }
  destroy() { cancelAnimationFrame(this.frame); this.watch.disconnect(); this.c.remove(); this.note.remove(); }
}
