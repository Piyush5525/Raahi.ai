import * as THREE from 'three';
import { iconPath } from '../components/icons';
import { STATUS_COLOR, type Line, type Mark } from './engine';
import { cut, flat, gap, lengthOf, nearest, strip, wipe, type P2 } from './ground';

/** A sign on the map. The ones that come first win when two would cover each other. */
export interface Sign { el: HTMLElement; at: THREE.Vector3; /** It stands over a model on the road. */ high?: boolean; /** Other places where it may stand. */ spots?: THREE.Vector3[] }
const CARS = ['#4f55e0', '#8f95ff', '#1d2147', '#1aabf0', '#b9bfea'], JAM_GAP = { moderate: 1.1, heavy: 0.62, severe: 0.42 } as Record<string, number>, MOST_CARS = 260;

function stripes(a: string, b: string) {
  const c = document.createElement('canvas'), g = c.getContext('2d')!;
  c.width = 32; c.height = 4;
  g.fillStyle = a; g.fillRect(0, 0, 32, 4);
  g.clearRect(18, 0, 14, 4);
  if (b) { g.fillStyle = b; g.fillRect(18, 0, 14, 4); }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = THREE.RepeatWrapping; t.repeat.set(1 / 0.9, 1); t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Everything on the roads of the 3D city that is not an ambulance: the other ways, slow and closed roads, reports and their signs. */
export class CityWays {
  readonly group = new THREE.Group();
  /** Signs of the ways, and those of the reports. */
  tags: Sign[] = []; pins: Sign[] = [];
  private ways = new THREE.Group(); private marks = new THREE.Group(); private props = new THREE.Group();
  private lines: Line[] = []; private behind: P2[] = []; private jam: { m: THREE.InstancedMesh; at: { l: P2[]; km: number; off: number; pace: number }[] } | null = null;
  private dashed = stripes('#fff', ''); private barred = stripes('#fff', '#d93636'); private wide = 1; private clock = 0;

  constructor(private box: HTMLElement, private onIncident: (id: string) => void, private onLine: (id: string) => void) { this.group.add(this.ways, this.marks, this.props); }

  setLines(lines: Line[], behind: P2[], wide: number) { this.lines = lines; this.behind = behind; this.draw(wide); this.cars(); }
  setBehind(behind: P2[], wide: number) { this.behind = behind; this.draw(wide); }
  /** Lines get thinner as the camera comes closer. */
  fit(wide: number) { if (Math.abs(wide / this.wide - 1) > 0.15) { this.draw(wide); return true; } return false; }

  private draw(wide: number) {
    this.wide = wide;
    [...this.ways.children].forEach(wipe);
    this.tags.forEach(t => t.el.remove());
    this.tags = [];
    const G = this.ways, w = 0.26 * wide;
    if (this.behind.length > 1) strip(G, this.behind, w * 0.9, 0.07, '#8f95ff', 0.95, 1);
    for (const l of this.lines) {
      const p = l.line.map(flat);
      if (p.length < 2 || l.tone === 'main') continue;
      const c = l.color ?? { other: '#7d84ad', closed: '#d93636', slow: '#f5b301', mark: '#7a2fc4', seg: '#4f55e0', done: '#8f95ff', road: '#8e95bd', main: '#4f55e0' }[l.tone];
      if (l.tone === 'other') {
        strip(G, p, w * 1.45, 0.06, '#ffffff', 0.95, 0.5);
        strip(G, p, w, 0.065, c, l.dash ? 1 : 0.92, 0.6, l.dash ? this.dashed : undefined);
      } else if (l.tone === 'closed') {
        strip(G, p, w * 2.1, 0.11, '#ffffff', 1, 5);
        strip(G, p, w * 1.7, 0.115, '#ffffff', 1, 5.1, this.barred);
      } else if (l.tone === 'seg' || l.tone === 'done') strip(G, p, w * 1.25, 0.105, c, 1, 4.5);
      else {
        for (let k = 3; k > 0; k--) strip(G, p, w * (1.5 + k * 0.5), 0.05 + k * 0.001, c, 0.1, 0.8);
        strip(G, p, w * 1.4, 0.1, c, l.tone === 'road' ? 0.92 : 1, 2.5);
      }
      if (l.tag) this.tag(l, p);
    }
  }
  /** The sign of a way stands where it runs farthest from the others. */
  private tag(l: Line, p: P2[]) {
    const main = this.lines.filter(o => o !== l && (o.tone === 'main' || o.tone === 'other') && o.line.length > 1).map(o => o.line.map(flat)), n = lengthOf(p);
    // the places along it, the one that lies farthest from the other ways first. When a sign is covered there, the next place is tried
    const spots = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8].flatMap(f => cut(p, n * f, n * f + 0.1).slice(0, 1)).map(q => ({ q, off: Math.min(12, ...main.map(m => nearest(m, q).off)) }))
      .sort((a, b) => b.off - a.off).filter((s, i, all) => i === 0 || s.off > Math.min(0.4, all[0].off / 3)).map(s => new THREE.Vector3(s.q[0], 0, s.q[1]));
    if (!spots.length) spots.push(new THREE.Vector3(p[0][0], 0, p[0][1]));
    const el = document.createElement('button');
    el.className = 'mapway'; el.textContent = l.tag!; el.setAttribute('aria-label', `Other way, ${l.tag}`);
    if (l.color) el.style.setProperty('--way', l.color);
    el.onclick = () => this.onLine(l.id);
    this.box.append(el);
    this.tags.push({ el, at: spots[0], spots });
  }

  setMarks(list: Mark[], selected: string) {
    [...this.marks.children].forEach(wipe); [...this.props.children].forEach(wipe);
    this.pins.forEach(p => p.el.remove());
    this.pins = list.map(i => {
      const l = i.path.map(flat), n = lengthOf(l), part = cut(l, n * 0.15, n * 0.65), c = STATUS_COLOR[i.status];
      for (let k = 3; k > 0; k--) strip(this.marks, part, 0.42 + k * 0.2, 0.06, c, 0.1, 1);
      strip(this.marks, part, 0.42, 0.09, c, 1, 3);
      const m = cut(l, n * 0.4, n * 0.4 + 0.1)[0] ?? l[0], to = cut(l, n * 0.4, n * 0.4 + 0.4).at(-1) ?? m, turn = gap(m, to) > 0.01 ? -Math.atan2(to[1] - m[1], to[0] - m[0]) : 0.6;
      const prop = i.status === 'closed' ? barrier() : i.crash ? crash() : null;
      if (prop) { prop.position.set(m[0], 0.05, m[1]); prop.rotation.y = turn; this.props.add(prop); }
      const el = document.createElement('button');
      el.className = `mappin ${i.status}${i.id === selected ? ' on' : ''}${i.needsReview ? ' needs' : ''}${i.text ? ' worded' : ''}`;
      el.setAttribute('aria-label', `${i.text ? `${i.text}, ` : ''}${i.road}, ${i.status}`);
      el.innerHTML = `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${iconPath(i.status)}"/></svg>`;
      if (i.text) { const s = document.createElement('span'); s.textContent = i.text; el.append(s); }
      el.dataset.id = i.id; el.onclick = () => this.onIncident(i.id);
      this.box.append(el);
      return { el, at: new THREE.Vector3(m[0], 0, m[1]), high: !!prop };
    });
  }
  scale(k: number) { for (const p of this.props.children) p.scale.setScalar(k); }

  /** Simulated traffic as standing and crawling cars. Only lines with a `jam` have them, and only the simulation gives one. */
  private cars() {
    if (this.jam) { wipe(this.jam.m); this.jam.m.dispose(); this.jam = null; }
    const at: { l: P2[]; km: number; off: number; pace: number }[] = [];
    for (const l of this.lines) {
      const step = l.jam && JAM_GAP[l.jam];
      if (!step) continue;
      const p = l.line.map(flat), km = lengthOf(p);
      for (let d = step / 2; d < km && at.length < MOST_CARS; d += step) at.push({ l: p, km, off: d, pace: l.jam === 'moderate' ? 0.25 : l.jam === 'heavy' ? 0.08 : 0.02 });
    }
    if (!at.length) return;
    const g = new THREE.BoxGeometry(0.3, 0.13, 0.15);
    g.translate(0, 0.17, 0);
    const m = new THREE.InstancedMesh(g, new THREE.MeshLambertMaterial(), at.length), c = new THREE.Color();
    at.forEach((_, i) => m.setColorAt(i, c.set(CARS[i % CARS.length])));
    m.castShadow = true; m.frustumCulled = false; m.renderOrder = 6;
    this.jam = { m, at }; this.group.add(m); this.crawl(0);
  }
  get moving() { return !!this.jam; }
  crawl(dt: number) {
    if (!this.jam) return;
    this.clock += dt;
    const D = new THREE.Object3D();
    this.jam.at.forEach((v, i) => {
      const d = (v.off + this.clock * v.pace) % v.km, s = cut(v.l, d, d + 0.2), a = s[0] ?? v.l[0], b = s.at(-1) ?? a, h = Math.atan2(b[1] - a[1], b[0] - a[0]), side = (i % 2 ? 0.1 : -0.1);
      D.position.set(a[0] - Math.sin(h) * side, 0, a[1] + Math.cos(h) * side); D.rotation.y = -h; D.updateMatrix();
      this.jam!.m.setMatrixAt(i, D.matrix);
    });
    this.jam.m.instanceMatrix.needsUpdate = true;
  }
  /** The way under a finger, or nothing. */
  lineAt(p: P2, within: number): string | null {
    let id: string | null = null, best = within;
    for (const l of this.lines) if (l.tone === 'other' && l.line.length > 1) { const d = nearest(l.line.map(flat), p).off; if (d < best) { best = d; id = l.id; } }
    return id;
  }
  destroy() { this.dashed.dispose(); this.barred.dispose(); }
}

const box = (g: THREE.Group, w: number, h: number, d: number, x: number, y: number, z: number, c: string, turn = 0) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshLambertMaterial({ color: c }));
  m.position.set(x, y + h / 2, z); m.rotation.y = turn; m.castShadow = true;
  g.add(m);
};
/** A barrier across a closed road. Its size is that of the ambulance beside it: a sign, not a true measure. */
function barrier() {
  const g = new THREE.Group();
  for (const z of [-1.6, 1.6]) box(g, 0.3, 1.5, 0.3, 0, 0, z, '#ffffff');
  for (const y of [0.55, 1.1]) for (let k = 0; k < 6; k++) box(g, 0.2, 0.36, 0.72, 0, y, -1.8 + k * 0.72, k % 2 ? '#ffffff' : '#d93636');
  return g;
}
/** Two cars that have met. */
function crash() {
  const g = new THREE.Group();
  for (const [x, z, turn, c] of [[-1.3, 0.35, 0.25, '#d93636'], [1.35, -0.3, 2.5, '#1aabf0']] as const) {
    const car = new THREE.Group();
    box(car, 2.4, 0.62, 1.15, 0, 0.18, 0, c); box(car, 1.25, 0.5, 1.02, -0.1, 0.8, 0, '#23263f');
    for (const a of [-0.75, 0.75]) for (const b of [-0.56, 0.56]) box(car, 0.46, 0.46, 0.16, a, 0, b, '#191b2c');
    car.position.set(x, 0, z); car.rotation.y = turn; g.add(car);
  }
  return g;
}
