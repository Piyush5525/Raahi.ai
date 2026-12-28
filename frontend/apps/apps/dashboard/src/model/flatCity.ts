import { lineLength, pointAt, type Geo, type LngLat } from '@raahi/shared';
import { covered, EMPTY, HOME, LINE_COLOR, STATUS_COLOR, type Camera, type MapEngine, type Move, type Scene } from './engine';
import { obstacles } from './labels';
import { alongLine, chains, Room, type Named } from './roadNames';

/** Width at zoom 13.5, the zoom from which it is drawn, and [fill, edge] by day and by night. */
const ROAD: Record<string, { w: number; from: number; day: [string, string]; night: [string, string] }> = {
  service: { w: 1, from: 15, day: ['#ffffff', '#d3d8f0'], night: ['#2a2f60', '#0d0f28'] }, living_street: { w: 1.4, from: 14, day: ['#ffffff', '#d3d8f0'], night: ['#2f3569', '#0d0f28'] }, road: { w: 1.4, from: 14, day: ['#ffffff', '#d3d8f0'], night: ['#2f3569', '#0d0f28'] },
  residential: { w: 1.4, from: 13.5, day: ['#ffffff', '#d3d8f0'], night: ['#2f3569', '#0d0f28'] }, unclassified: { w: 1.6, from: 13, day: ['#ffffff', '#cdd2ee'], night: ['#343a72', '#0d0f28'] },
  tertiary: { w: 2.6, from: 0, day: ['#ffffff', '#c2c8e8'], night: ['#3d4480', '#0d0f28'] }, secondary: { w: 3.8, from: 0, day: ['#ffffff', '#a9b1dc'], night: ['#525a9c', '#0d0f28'] },
  primary: { w: 4.6, from: 0, day: ['#ffeabb', '#d9ad57'], night: ['#80704a', '#0d0f28'] }, trunk: { w: 5.4, from: 0, day: ['#fbd488', '#c68a26'], night: ['#a98748', '#0d0f28'] }, motorway: { w: 6, from: 0, day: ['#f8c25f', '#b87a17'], night: ['#c29543', '#0d0f28'] },
};
const KINDS = Object.keys(ROAD), FONT = '"Figtree Variable", "Segoe UI", sans-serif', SIGN = { closed: '–', partial: '!', uncertain: '?', open: '✓' } as const;
/** From which zoom the names of each kind of road are written, by rank. */
const NAMES_FROM = [11.6, 12.2, 12.8, 13.7, 15];
interface Road { line: Float64Array; box: [number, number, number, number]; kind: string; name: string; ref: string; link: boolean }
interface Spotted { name: string; kind: string; at: LngLat }
const X = (lng: number) => (lng + 180) / 360, Y = (lat: number) => { const s = Math.sin((lat * Math.PI) / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };

/** A plain flat map of our own OpenStreetMap roads. For the driver, and for a computer that cannot draw 3D. Uses no map service. */
export class FlatCity implements MapEngine {
  private c = document.createElement('canvas'); private s: Scene = EMPTY; private roads: Road[] = []; private named: Named[] = []; private spots: Spotted[] = []; private night = false; private at = { x: 0, y: 0, zoom: HOME.zoom }; private frame = 0; private watch: ResizeObserver;
  private held = new Map<number, { x: number; y: number }>(); private moved = 0; private note: HTMLElement;
  constructor(private el: HTMLElement, roads: Promise<Geo>, start: Camera = HOME, places?: Promise<Geo>) {
    this.look(start);
    this.c.className = 'flat'; this.c.tabIndex = 0; this.c.setAttribute('aria-label', 'Flat road map. Arrow keys move it, plus and minus zoom, Enter chooses the place in the middle.'); el.append(this.c);
    this.note = document.createElement('p'); this.note.className = 'credit'; this.note.innerHTML = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>'; el.append(this.note);
    this.watch = new ResizeObserver(() => { this.clear = null; this.draw(); }); this.watch.observe(el);
    this.c.addEventListener('wheel', e => { e.preventDefault(); this.zoom(e.deltaY < 0 ? 0.3 : -0.3, e.offsetX, e.offsetY); }, { passive: false });
    this.c.addEventListener('pointerdown', e => { this.c.setPointerCapture(e.pointerId); this.held.set(e.pointerId, { x: e.offsetX, y: e.offsetY }); if (this.held.size === 1) this.moved = 0; });
    this.c.addEventListener('pointermove', e => this.drag(e));
    for (const n of ['pointerup', 'pointercancel'] as const) this.c.addEventListener(n, e => { if (this.held.delete(e.pointerId) && n === 'pointerup' && this.moved < 5) this.click(e.offsetX, e.offsetY); });
    for (const n of ['focus', 'blur']) this.c.addEventListener(n, () => this.draw());
    this.c.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); return this.click(this.middle.x, this.middle.y); } const k = { ArrowLeft: [-60, 0], ArrowRight: [60, 0], ArrowUp: [0, -60], ArrowDown: [0, 60] }[e.key]; if (k) { e.preventDefault(); this.shift(k[0], k[1]); } else if (e.key === '+' || e.key === '=') this.zoom(0.5); else if (e.key === '-') this.zoom(-0.5); });
    roads.then(g => { this.roads = g.features.flatMap(f => { const p = f.properties as { kind: string; name: string; ref?: string; link?: number }; return ((f.geometry.type === "LineString" ? [f.geometry.coordinates] : f.geometry.type === "MultiLineString" ? f.geometry.coordinates : []) as LngLat[][]).map(l => this.road(l, p)); }); this.named = chains(this.roads.filter(r => !r.link)); this.draw(); }).catch(() => {});
    places?.then(g => { this.spots = g.features.flatMap(f => (f.geometry.type === 'Point' ? [{ ...(f.properties as { name: string; kind: string }), at: f.geometry.coordinates as LngLat }] : [])); this.draw(); }).catch(() => {});
  }
  private road(l: LngLat[], p: { kind: string; name: string; ref?: string; link?: number }): Road { const line = new Float64Array(l.length * 2), box: Road['box'] = [9, 9, -9, -9]; l.forEach((p, i) => { const x = X(p[0]), y = Y(p[1]); line[2 * i] = x; line[2 * i + 1] = y; box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y); }); return { line, box, kind: p.kind, name: p.name, ref: p.ref ?? '', link: !!p.link }; }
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
    if (t) this.s.onPick('trip', t.id); else if (i) this.s.onPick('incident', i.id); else if (h) this.s.onPick('hospital', h.id); else { const way = this.s.onLine && this.s.lines.filter(l => l.tone === 'other' || l.tone === 'main').find(l => l.line.some((p, n) => { if (!n) return false; const a = this.px(l.line[n - 1]), b = this.px(p), dx = b.x - a.x, dy = b.y - a.y, t = Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(a.x + dx * t - x, a.y + dy * t - y) < 12; })); if (way) this.s.onLine!(way.id); else this.s.onPlace(this.place(x, y)); }
  }
  private draw() { cancelAnimationFrame(this.frame); this.frame = requestAnimationFrame(() => this.paint()); }
  private paint() {
    const w = this.el.clientWidth, h = this.el.clientHeight, r = devicePixelRatio || 1, g = this.c.getContext('2d'), night = this.night; if (!g || !w) return;
    if (this.c.width !== Math.round(w * r) || this.c.height !== Math.round(h * r)) { this.c.width = Math.round(w * r); this.c.height = Math.round(h * r); }
    const land = night ? '#14173a' : '#eceefc', ink = night ? '#eef0ff' : '#1d2147', halo = night ? '#14173a' : '#ffffff';
    g.setTransform(r, 0, 0, r, 0, 0); g.fillStyle = land; g.fillRect(0, 0, w, h); g.lineCap = g.lineJoin = 'round';
    const k = this.k, m = this.middle, z = this.at.zoom, ox = m.x - this.at.x * k, oy = m.y - this.at.y * k, wide = Math.max(0.6, 2 ** ((z - 13.5) * 0.7)), inside = (b: Road['box']) => b[2] * k + ox > 0 && b[0] * k + ox < w && b[3] * k + oy > 0 && b[1] * k + oy < h;
    // the edges of all roads first, then their surfaces, small roads below large ones: so roads that meet flow into each other
    const paths = new Map<string, Path2D>();
    for (const o of this.roads) { const s = ROAD[o.kind] ?? ROAD.road; if (s.from > z || o.link && z < 12.6 || !inside(o.box)) continue; const key = `${o.kind in ROAD ? o.kind : 'road'}${o.link ? '+' : ''}`; let p = paths.get(key); if (!p) paths.set(key, (p = new Path2D())); p.moveTo(o.line[0] * k + ox, o.line[1] * k + oy); for (let i = 2; i < o.line.length; i += 2) p.lineTo(o.line[i] * k + ox, o.line[i + 1] * k + oy); }
    for (const top of [0, 1]) for (const kind of KINDS) for (const link of ['+', '']) { const p = paths.get(kind + link), s = ROAD[kind]; if (!p) continue; const width = s.w * wide * (link ? 0.6 : 1); if (!top && width < 1.1) continue; g.lineWidth = top ? width : width + Math.min(2.4, 1 + width * 0.18); g.strokeStyle = s[night ? 'night' : 'day'][top ? 0 : 1]; g.stroke(p); }

    const trace = (l: LngLat[]) => { g.beginPath(); l.forEach((p, i) => { const q = this.px(p); if (i) g.lineTo(q.x, q.y); else g.moveTo(q.x, q.y); }); };
    const stroke = (l: LngLat[], colour: string, width: number, dash: number[] = []) => { if (l.length < 2) return; trace(l); g.setLineDash(dash); g.strokeStyle = colour; g.lineWidth = width; g.stroke(); g.setLineDash([]); };
    for (const t of [...this.s.trips].sort((a, b) => Number(a.on) - Number(b.on))) { stroke(t.line, '#fff', t.on ? 11 : 6); stroke(t.line, t.on ? '#0fa968' : '#8e95bd', t.on ? 7 : 4); }
    const room = new Room(w, h), main: LngLat[][] = [];
    for (const tone of ['road', 'other', 'main', 'done', 'slow', 'mark', 'seg', 'closed'] as const) for (const l of this.s.lines) {
      if (l.tone !== tone) continue;
      if (tone === 'other') { stroke(l.line, halo, 7); stroke(l.line, l.color ?? (night ? '#7c84b8' : '#9298bd'), 4, l.dash ? [9, 8] : []); }
      else if (tone === 'main') { main.push(l.line); stroke(l.line, halo, 15); stroke(l.line, night ? '#c5c8ff' : '#262b94', 11); stroke(l.line, l.color ?? (night ? '#5b62f0' : LINE_COLOR.main), 7.5); this.arrows(g, l.line); }
      else { const thin = tone === 'seg' || tone === 'road' || tone === 'done'; if (!thin) stroke(l.line, '#fff', 12); stroke(l.line, l.color ?? LINE_COLOR[tone], tone === 'done' ? 7.5 : thin ? 4 : 8); if (tone === 'closed') stroke(l.line, '#fff', 3, [4, 6]); }
    }
    if (this.s.behind) stroke(this.s.behind, night ? '#565c94' : '#aab0d2', 8);
    for (const i of this.s.incidents) stroke(i.path, STATUS_COLOR[i.status], 6);

    // what must stay readable takes its room first; then the names of the ends, the other hospitals, places, road numbers and road names
    const from = this.el.getBoundingClientRect(); for (const o of obstacles()) room.take(o.left - from.left - 3, o.top - from.top - 3, o.right - from.left + 3, o.bottom - from.top + 3);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    const dot = (p: LngLat, size: number, fill: string, sign: string, text = '#fff', ring = '#fff') => { const q = this.px(p); g.beginPath(); g.arc(q.x, q.y, size + 1.5, 0, 7); g.fillStyle = '#1d214733'; g.fill(); g.beginPath(); g.arc(q.x, q.y, size, 0, 7); g.fillStyle = fill; g.fill(); g.lineWidth = 3; g.strokeStyle = ring; g.stroke(); g.fillStyle = text; g.font = `700 ${Math.round(size * 1.05)}px ${FONT}`; g.fillText(sign, q.x, q.y + 1); room.take(q.x - size, q.y - size, q.x + size, q.y + size); return q; };
    for (const v of this.s.incidents) dot(lineLength(v.path) > 0 ? pointAt(v.path, lineLength(v.path) * 0.4) : v.path[0], v.id === this.s.selected ? 15 : 11, v.status === 'partial' ? '#a85f00' : STATUS_COLOR[v.status], SIGN[v.status]);
    const END = { from: ['#0b6b40', 'A'], to: ['#b3202c', 'B'], on: ['#4f55e0', 'H'] } as const;
    const marks = [...this.s.hospitals].sort((a, b) => Number(a.tone !== 'plain') - Number(b.tone !== 'plain')).map(v => ({ v, q: v.tone === 'plain' ? dot(v.at, 11, '#ffffff', 'H', '#c2202e', '#d93636') : dot(v.at, 16, END[v.tone][0], END[v.tone][1]) }));
    for (const l of main) for (let i = 1; i < l.length; i++) { const a = this.px(l[i - 1]), b = this.px(l[i]), n = Math.min(400, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 8)); for (let j = 0; j <= n; j++) { const x = a.x + ((b.x - a.x) * j) / (n || 1), y = a.y + ((b.y - a.y) * j) / (n || 1); if (x > -9 && x < w + 9 && y > -9 && y < h + 9) room.take(x - 6, y - 6, x + 6, y + 6, 1); } }
    const words = (text: string, x: number, y: number, colour = ink, edge = halo) => { g.lineWidth = 4; g.strokeStyle = edge; g.strokeText(text, x, y); g.fillStyle = colour; g.fillText(text, x, y); };
    for (const { v, q } of [...marks].sort((a, b) => Number(a.v.tone === 'plain') - Number(b.v.tone === 'plain'))) {
      const end = v.tone !== 'plain', size = end ? 14 : 13, off = end ? 32 : 26; g.font = `${end ? 700 : 600} ${size}px ${FONT}`; const half = g.measureText(v.name).width / 2 + (end ? 8 : 3), high = end ? 12 : 9;
      let best = { x: 0, y: 0, cost: Infinity };
      for (const [dx, dy] of [[0, off], [0, -off], [half + off - 10, 0], [10 - half - off, 0]]) { const x = end ? Math.min(w - half - 4, Math.max(half + 4, q.x + dx)) : q.x + dx, y = q.y + dy, cost = room.cost(x - half, y - high, x + half, y + high); if (cost < best.cost) best = { x, y, cost }; }
      if (!end && best.cost > 0) continue;
      if (end) { g.beginPath(); g.roundRect(best.x - half, best.y - high, 2 * half, 2 * high, 8); g.fillStyle = night ? '#272b56' : '#ffffff'; g.fill(); g.lineWidth = 1.5; g.strokeStyle = night ? '#8f96e8' : END[v.tone as 'from'][0]; g.stroke(); g.fillStyle = ink; g.fillText(v.name, best.x, best.y + 0.5); } else words(v.name, best.x, best.y);
      room.take(best.x - half, best.y - high, best.x + half, best.y + high);
    }
    const quiet = night ? '#c0c5f0' : '#454b7a';
    for (const p of this.spots) {
      if (z < (p.kind === 'stop' ? 13.2 : p.kind === 'junction' ? 12.3 : 11.6)) continue; const q = this.px(p.at); if (q.x < 0 || q.y < 0 || q.x > w || q.y > h) continue;
      g.font = `650 12.5px ${FONT}`; const half = g.measureText(p.name).width / 2 + 2, side = [[0, 13], [0, -13], [half + 8, 0], [-half - 8, 0]].find(([x, y]) => !room.cost(q.x + x - half, q.y + y - 8, q.x + x + half, q.y + y + 8)); if (!side || room.cost(q.x - 3, q.y - 3, q.x + 3, q.y + 3) > 8) continue;
      g.fillStyle = quiet; g.strokeStyle = halo; g.lineWidth = 2; g.beginPath(); if (p.kind === 'station') g.rect(q.x - 4, q.y - 4, 8, 8); else g.arc(q.x, q.y, 3.5, 0, 7); g.stroke(); g.fill(); words(p.name, q.x + side[0], q.y + side[1], quiet); room.take(q.x + side[0] - half, q.y + side[1] - 8, q.x + side[0] + half, q.y + side[1] + 8);
    }
    const written = new Map<string, [number, number][]>();
    for (const sign of [true, false]) for (const n of this.named) {
      if (n.sign !== sign || z < (sign ? 11 : NAMES_FROM[n.rank]) || !inside(n.box)) continue;
      const p: number[] = []; for (let i = 0; i < n.line.length; i += 2) { const x = n.line[i] * k + ox, y = n.line[i + 1] * k + oy; if (x > -40 && x < w + 40 && y > -40 && y < h + 40) p.push(x, y); else if (p.length > 3) break; else p.length = 0; } if (p.length < 4) continue;
      const near = written.get(n.text) ?? [], size = sign ? 11 : n.rank < 2 ? 13 : 12; g.font = `${sign ? 700 : 600} ${size}px ${FONT}`; const width = g.measureText(n.text).width + (sign ? 10 : 6), half = (ROAD.trunk.w * wide) / 2 + size / 2 + 5;
      if (near.some(([x, y]) => p.some((_, i) => i % 2 === 0 && Math.hypot(p[i] - x, p[i + 1] - y) < (sign ? 90 : 60)))) continue;
      const fit = alongLine(p, sign ? 22 : width, sign ? 17 : size + 3, room, sign ? [0] : [0, half, -half], sign ? [width / 2 + 2, 10] : undefined); if (!fit || near.some(([x, y]) => Math.hypot(fit.x - x, fit.y - y) < (sign ? 420 : 340))) continue;
      written.set(n.text, [...near, [fit.x, fit.y]]);
      if (sign) { g.beginPath(); g.roundRect(fit.x - width / 2, fit.y - 9, width, 18, 5); g.fillStyle = night ? '#1f5c41' : '#0b6b47'; g.fill(); g.lineWidth = 1.5; g.strokeStyle = '#ffffff'; g.stroke(); g.fillStyle = '#ffffff'; g.fillText(n.text, fit.x, fit.y + 0.5); }
      else { g.save(); g.translate(fit.x, fit.y); g.rotate(fit.angle); words(n.text, 0, 0, n.rank < 2 ? (night ? '#ffe3a6' : '#5a3b00') : quiet); g.restore(); }
    }
    if (this.s.pin) dot(this.s.pin, 12, '#4f55e0', '+');
    for (const t of this.s.trips) if (t.at) this.car(g, t.at, t.on ? 18 : 14, t.urgent ? '#b82626' : '#4a50d9', 1);
    if (this.s.car) this.car(g, this.s.car.at, 19, '#4a50d9', this.s.car.lost ? 0.45 : 1);
    if (this.c.matches(':focus-visible')) { g.beginPath(); g.moveTo(m.x - 14, m.y); g.lineTo(m.x + 14, m.y); g.moveTo(m.x, m.y - 14); g.lineTo(m.x, m.y + 14); g.lineWidth = 5; g.strokeStyle = halo; g.stroke(); g.lineWidth = 2; g.strokeStyle = ink; g.stroke(); }
  }
  /** Small arrows on the chosen route: the direction from A to B. */
  private arrows(g: CanvasRenderingContext2D, l: LngLat[]) {
    let left = 60; g.strokeStyle = '#ffffff'; g.lineWidth = 2;
    for (let i = 1; i < l.length; i++) { const a = this.px(l[i - 1]), b = this.px(l[i]), d = Math.hypot(b.x - a.x, b.y - a.y); if (d < 0.01) continue; const u = (b.x - a.x) / d, v = (b.y - a.y) / d; let at = left; for (; at < d; at += 110) { const x = a.x + u * at, y = a.y + v * at; if (x < 0 || y < 0 || x > this.el.clientWidth || y > this.el.clientHeight) continue; g.beginPath(); g.moveTo(x - 3 * u - 3 * v, y - 3 * v + 3 * u); g.lineTo(x + 2 * u, y + 2 * v); g.lineTo(x - 3 * u + 3 * v, y - 3 * v - 3 * u); g.stroke(); } left = at - d; }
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
