import { ARCS, JUNCTIONS, insidePolygon, CITY_BOUNDARY, type LngLat } from '@raahi/shared';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { ambulance } from './ambulance';
import { AHEAD_COLOR, trafficParts, type AheadLevel } from './ahead';
import { CityWays, type Sign } from './cityWays';
import { calm, HOME, type Camera, type CityTrip, type Line, type Mark, type Move, type Spot } from './engine';
import { cut, flat, gap, lengthOf, nearest, ribbon, round, strip, wipe, type P2 } from './ground';

/** The 3D city of the redesign. Real Gurugram roads (OpenStreetMap), decorative buildings. 1 unit = 100 m, +x east, +z south. */
const seed = (a: number, b: number) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };
const noise = (x: number, y: number) => { const i = Math.floor(x), j = Math.floor(y), s = (t: number) => t * t * (3 - 2 * t), u = s(x - i), v = s(y - j), a = seed(i, j), b = seed(i + 1, j), c = seed(i, j + 1), d = seed(i + 1, j + 1); return (a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v; };
const width = (k: number) => (k >= 40 ? 0.36 : k >= 34 ? 0.27 : k >= 28 ? 0.2 : k >= 24 ? 0.15 : 0.1);
const ROADS = ARCS.filter(a => a.back === -1 || a.id < a.back).map(a => ({ k: a.kmh, l: a.line.map(flat), w: width(a.kmh) }));
const J = Object.fromEntries(JUNCTIONS.map(j => [j.id, flat(j.position)])) as Record<string, P2>, CITY = CITY_BOUNDARY.map(flat);
const HUBS: [P2, number, number][] = [[J.CYB, 13, 8], [J.IFF, 8, 5.4], [J.SIK, 9, 5], [J.GHT, 9, 5.4], [J.RAJ, 5, 3.6], [J.MCC, 6, 3], [J.S56, 6, 3]];
const PARKS = ([[67, 65.5, 6], [115, 60, 13], [108, 5, 13], [20, 10, 7], [52, 38, 3.2], [90, 40, 4], [60, 75, 3]] as const).map(([a, b, r]) => [...flat([77 + a / 1000, 28.4 + b / 1000]), r] as [number, number, number]);
const inPark = (x: number, z: number) => PARKS.some(p => Math.hypot(x - p[0], z - p[1]) + (noise(x * 0.35, z * 0.35) - 0.5) * 4 < p[2]);
const DAY = { bg: '#e9ebfd', ground: '#e6e9fd', park: '#cdeedd', road: '#ffffff', edge: '#a8b2ea', main: '#ffffff', b: ['#ffffff', '#fbfbff', '#f4f5ff', '#eceeff', '#dfe3fd'], t: ['#8b91f6', '#a9aefb', '#7d84f0', '#9fdcf8'], tree: ['#93d8b4', '#aee4c8', '#82cda6'], sun: '#fff4e6', sunI: 1.55, sky: '#ffffff', gr: '#cfd4fa', hemi: 2.05, car: ['#4f55e0', '#8f95ff', '#1d2147', '#1aabf0', '#b9bfea'], path: '#0b8f55', glow: '#2fc98a', done: '#8f95ff' };
const NIGHT: typeof DAY = { bg: '#11142f', ground: '#181c3e', park: '#17403f', road: '#4a529c', edge: '#262c5e', main: '#727bd8', b: ['#2b3068', '#30366f', '#272c5e', '#363c7a', '#232755'], t: ['#5258cf', '#4348b8', '#6067dd', '#2a7fae'], tree: ['#1f5b50', '#286b5c', '#184a44'], sun: '#8f96ff', sunI: 3.2, sky: '#aab0ff', gr: '#3a4180', hemi: 3, car: ['#ffe9a8', '#8fdcff', '#aeb2ff', '#ff9d98'], path: '#22c98a', glow: '#2fc98a', done: '#7f86f2' };

/** Road pieces near each square, so buildings can keep off the roads and line up with them. */
const CELL = 3, GRID = new Map<string, [P2, P2, number][]>(), key = (x: number, z: number) => `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`;
for (const r of ROADS) for (let i = 1; i < r.l.length; i++) { const a = r.l[i - 1], b = r.l[i], n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 1.5) || 1, seen = new Set<string>(); for (let k = 0; k <= n; k++) for (let u = -1; u < 2; u++) for (let v = -1; v < 2; v++) seen.add(key(a[0] + ((b[0] - a[0]) * k) / n + u * CELL, a[1] + ((b[1] - a[1]) * k) / n + v * CELL)); seen.forEach(q => { const l = GRID.get(q); if (l) l.push([a, b, r.w]); else GRID.set(q, [[a, b, r.w]]); }); }
const nearRoad = (x: number, z: number): [number, number] => { let best = 9, ang = 0; for (const [a, b, w] of GRID.get(key(x, z)) ?? []) { const dx = b[0] - a[0], dz = b[1] - a[1], q = dx * dx + dz * dz || 1, t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / q)), d = Math.hypot(x - a[0] - dx * t, z - a[1] - dz * t) - w; if (d < best) { best = d; ang = Math.atan2(dz, dx); } } return [best, ang]; };
/** `now`: how far along its line the vehicle is. `at`: where it stands, null when nobody knows. `trail`: the places it was really seen at. */
interface Live { trip: CityTrip; line: P2[]; km: number; now: number; at: P2 | null; turn: number; trail: P2[]; wide: number; car: THREE.Group; path: THREE.Group; chip: HTMLButtonElement; /** Seconds in which the vehicle reaches a new place. */ ease: number; drawn: number }
export class ThreeCity {
  private r: THREE.WebGLRenderer; private scene = new THREE.Scene(); private cam = new THREE.PerspectiveCamera(28, 1, 1, 900); private orbit: OrbitControls; private tags = document.createElement('div');
  private night = false; private trips = new Map<string, Live>(); private ways: CityWays; private roads: Sign[] = []; private goals: Sign[] = []; private areas = new THREE.Group(); private van: THREE.Group | null = null; private reach = 1; private names: Sign[] = []; private squares: Sign[] = []; private subject: P2[] = []; private busy = 2; private drawn = 0; private phone = false; private homes = new Map<string, THREE.Group>(); private world = new THREE.Group(); private boxes: { m: THREE.InstancedMesh; at: P2[]; full: THREE.Matrix4[] }[] = [];
  private goal: { to: THREE.Vector3; pos: THREE.Vector3 } | null = null; private following: string | null = null; private free = { x: 0, y: 0, w: 1, h: 1 }; private raf = 0; private last = 0; private view: '3d' | 'top' = '3d'; private logo = new Image(); private light!: THREE.Texture; private watch: ResizeObserver; private dead = false; private pick: (id: string) => void = () => {};
  constructor(private el: HTMLElement, private onIncident: (id: string) => void, private onHospital: (id: string) => void, private onLost: () => void, private onGround: (p: LngLat) => void = () => {}, private onWay: (id: string) => boolean = () => false) {
    this.phone = el.clientWidth < 900 || matchMedia('(pointer: coarse)').matches;
    this.r = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }); /* throws without WebGL: the caller then shows ModelCity */
    this.r.setPixelRatio(Math.min(Math.max(devicePixelRatio, 1.5), this.phone ? 1.5 : 2)); this.r.shadowMap.enabled = true; this.r.shadowMap.type = THREE.PCFSoftShadowMap; this.r.shadowMap.autoUpdate = false; this.r.toneMapping = THREE.NoToneMapping;
    Object.assign(this.r.domElement.style, { position: 'absolute', inset: '0', width: '100%', height: '100%' }); this.tags.className = 'maptags'; el.append(this.r.domElement, this.tags);
    this.scene.environment = new THREE.PMREMGenerator(this.r).fromScene(new RoomEnvironment(), 0.03).texture; this.ways = new CityWays(this.tags, id => this.onIncident(id), id => void this.onWay(id)); this.scene.add(this.world, this.ways.group, this.areas);
    const c = document.createElement('canvas'); c.width = 64; c.height = 8; const g = c.getContext('2d')!; const k = g.createLinearGradient(0, 0, 64, 0); k.addColorStop(0, '#fff0'); k.addColorStop(0.45, '#ffffffc0'); k.addColorStop(0.5, '#fff0'); g.fillStyle = k; g.fillRect(0, 0, 64, 8); this.light = new THREE.CanvasTexture(c); this.light.wrapS = THREE.RepeatWrapping; this.light.repeat.set(1 / 3.4, 1);
    this.orbit = new OrbitControls(this.cam, this.r.domElement); Object.assign(this.orbit, { enableDamping: true, dampingFactor: 0.08, screenSpacePanning: false, minDistance: 12, maxDistance: 190, maxPolarAngle: 1.2 }); this.orbit.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE }; this.orbit.touches = { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE };
    this.orbit.addEventListener('start', () => { this.goal = null; this.held = { id: this.following, at: this.orbit.target.clone() }; this.following = null; });
    // a tap is no drag: the map stays on the vehicle
    this.orbit.addEventListener('end', () => { if (this.held?.id && this.held.at.distanceTo(this.orbit.target) < 0.05) this.following = this.held.id; this.held = null; });
    this.taps();
    this.orbit.addEventListener('change', () => { this.busy = 2; });
    this.r.domElement.addEventListener('webglcontextlost', () => { if (!this.dead) this.onLost(); });
    this.home(false); this.build(); this.addSquares(); this.addRoads(); this.logo.src = './logo.svg';
    this.watch = new ResizeObserver(() => this.size()); this.watch.observe(el); this.size(); this.raf = requestAnimationFrame(this.tick);
  }
  private held: { id: string | null; at: THREE.Vector3 } | null = null;
  /** A tap on the ground is a tap on a way, or on a place. */
  private taps() {
    let from: [number, number] | null = null;
    const c = this.r.domElement, ray = new THREE.Raycaster(), ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    c.addEventListener('pointerdown', e => { from = [e.clientX, e.clientY]; });
    c.addEventListener('pointerup', e => {
      if (!from || Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 6) return;
      const b = c.getBoundingClientRect(), hit = new THREE.Vector3();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, 1 - ((e.clientY - b.top) / b.height) * 2), this.cam);
      if (!ray.ray.intersectPlane(ground, hit)) return;
      const way = this.ways.lineAt([hit.x, hit.z], 0.9 * this.wide());
      if (!way || !this.onWay(way)) this.onGround(round(hit.x, hit.z));
    });
  }
  /** The camera looks at the middle of the space that the panels leave free. */
  private size() {
    const w = this.el.clientWidth || 1, h = this.el.clientHeight || 1;
    this.panels = this.measure();
    let left = 34, right = w - 34, top = w < 900 && (document.querySelector('.traffickey') || this.ways.pins.length) ? 124 : 96, bottom = h - 40;
    if (w >= 900) {
      for (const p of this.panels) {
        if (p.soft) continue;
        if (p.b < 90) top = Math.max(top, p.b + 60);  // room for the name of a hospital
        else if (p.t < 130 && p.b < 270 && p.l > 200 && p.r < w - 200) top = Math.max(top, p.b + 30);  // the next turn
        else if (p.t > h * 0.6) bottom = Math.min(bottom, p.t - 34);
        else if (p.r - p.l > 200 && p.l < 40) left = Math.max(left, p.r + 34);
        else if (p.r - p.l > 200 && p.r > w - 40 || p.r - p.l < 70 && p.l > w / 2) right = Math.min(right, p.l - 34);
      }
    } else for (const p of this.panels) {
      if (p.soft) continue;
      if (p.r - p.l < 70 && p.l > w / 2 && p.t > 80) right = Math.min(right, p.l - 14);
      else if (p.t > 60 && p.t < 130 && p.b < h * 0.65) top = Math.max(top, p.b + 24);  // the next turn, or a notice
    }
    this.free = { x: (left + right) / 2, y: (top + bottom) / 2, w: Math.max(120, right - left), h: Math.max(120, bottom - top) };
    this.r.setSize(w, h, false);
    this.cam.aspect = w / h;
    this.cam.setViewOffset(w, h, w / 2 - this.free.x, h / 2 - this.free.y, w, h);
    this.cam.updateProjectionMatrix();
    this.busy = 2;
  }
  /** How far down the map can be seen: on a phone it goes on a little under the sheet. */
  private end = 0;
  /** soft: signs keep clear of it, but the camera does not move for it. */
  private panels: { l: number; t: number; r: number; b: number; soft?: boolean }[] = []; private measuredAt = 0;
  /** Where bars and panels cover the map now. On a phone the cards are in the sheet, also those that are scrolled out of sight. */
  private measure() {
    const o = this.el.getBoundingClientRect(), sheet = o.width < 900 ? document.querySelector('.ui .cols')?.getBoundingClientRect() : null; this.measuredAt = performance.now();
    this.end = sheet && sheet.width > o.width * 0.8 && sheet.top > o.top + 80 ? Math.min(o.height, sheet.top - o.top) : o.height;
    return [...document.querySelectorAll('.topbar > *, .side, .col.left > .card, .col.right > .card, .zoom, .nexthour, .simline, .mapkey, .turnbar, .simonly, .demo, .traffickey, .mapcredit, .dock, .recentre')].filter(e => o.width >= 900 || !e.matches('.side, .card')).map(e => ({ r: e.getBoundingClientRect(), soft: e.matches('.recentre') })).filter(({ r }) => r.width > 4 && r.height > 4 && r.top < o.bottom).map(({ r, soft }) => ({ soft, l: r.left - o.left, t: r.top - o.top, r: r.right - o.left, b: r.bottom - o.top })).concat(this.end < o.height ? [{ l: 0, t: this.end, r: o.width, b: o.height + 200, soft: false }] : []);
  }
  private place(x: number, z: number, d: number, yaw: number, tilt: number, smooth = true) {
    const to = new THREE.Vector3(x, 0, z), a = (yaw * Math.PI) / 180, t = (tilt * Math.PI) / 180;
    const pos = new THREE.Vector3(x + Math.sin(a) * Math.cos(t) * d, Math.sin(t) * d, z + Math.cos(a) * Math.cos(t) * d);
    this.busy = 2;
    if (smooth && !calm()) { this.goal = { to, pos }; return; }
    this.orbit.target.copy(to); this.cam.position.copy(pos); this.goal = null;
  }
  private angles(): [number, number] { return this.view === 'top' ? [0, 88] : [this.el.clientWidth < 900 ? -62 : -28, 43]; }
  /** The nearest camera that still shows all these points in the free space. */
  private frame(points: P2[], smooth = true) {
    const [yaw, tilt] = this.angles(), a = (yaw * Math.PI) / 180, t = (tilt * Math.PI) / 180, F = this.el.clientHeight / 2 / Math.tan((this.cam.fov * Math.PI) / 360) || 1;
    const right = [Math.cos(a), -Math.sin(a)], away = [-Math.sin(a), -Math.cos(a)];  // on the ground: to the right of the picture, and away from the camera
    const xs = points.map(p => p[0]), zs = points.map(p => p[1]);
    const mid = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...zs) + Math.max(...zs)) / 2];
    let [x, z] = mid, d = 26;
    for (; d < 185; d *= 1.06) {
      let fits = false; [x, z] = mid;
      for (let n = 0; n < 6; n++) {
        // a place beside or behind the camera: too near, and what follows would be nonsense
        if (points.some(p => d + ((p[0] - x) * away[0] + (p[1] - z) * away[1]) * Math.cos(t) < d * 0.2)) { fits = false; break; }
        const seen = points.map(p => { const r = (p[0] - x) * right[0] + (p[1] - z) * right[1], f = (p[0] - x) * away[0] + (p[1] - z) * away[1], deep = Math.max(1, d + f * Math.cos(t)); return [(r / deep) * F, ((f * Math.sin(t)) / deep) * F]; });
        const l = Math.min(...seen.map(p => p[0])), r = Math.max(...seen.map(p => p[0])), b = Math.min(...seen.map(p => p[1])), u = Math.max(...seen.map(p => p[1]));
        fits = r - l <= this.free.w && u - b <= this.free.h;
        const side = (((l + r) / 2) * d) / F, up = (((b + u) / 2) * d) / F / Math.max(0.3, Math.sin(t));
        x += right[0] * side + away[0] * up; z += right[1] * side + away[1] * up;
      }
      if (fits) break;
    }
    if (d >= 185) { [x, z] = mid; d = 185; }
    this.place(x, z, d, yaw, tilt, smooth);
  }
  private home(smooth = true) { this.frame(this.subject.length ? this.subject : [[-46, 30], [40, 30], [46, -38], [-30, -40]], smooth); }
  /** Shows all of these places. */
  fit(points: LngLat[]) { this.following = null; this.subject = points.map(flat); this.size(); this.home(); }
  camera(): Camera { const o = this.orbit.target; return { center: round(o.x, o.z), zoom: 12.4 + Math.log2(112 / Math.max(5, this.cam.position.distanceTo(o))) }; }
  look(c: Camera) { if (c === HOME) return this.home(false); const [x, z] = flat(c.center), [yaw, tilt] = this.angles(); this.place(x, z, Math.min(185, Math.max(14, 112 / 2 ** (c.zoom - 12.4))), yaw, tilt, false); }

  private build() {
    const C = this.night ? NIGHT : DAY, W = this.world, flatMat = (c: string) => new THREE.MeshLambertMaterial({ color: c });
    W.traverse(o => { const m = o as THREE.Mesh; if (m.isMesh) { m.geometry.dispose(); (m.material as THREE.Material).dispose(); } }); W.clear(); this.boxes = [];
    this.scene.background = new THREE.Color(C.bg); this.scene.fog = new THREE.Fog(C.bg, 90, 230); this.scene.environmentIntensity = this.night ? 0.35 : 0.4;
    const sun = new THREE.DirectionalLight(C.sun, C.sunI), S = 85; sun.position.set(-S * 0.9, S * 1.15, S * 0.35); sun.castShadow = true; const size = Math.min(8192, this.r.capabilities.maxTextureSize, this.phone ? 2048 : 4096); sun.shadow.mapSize.set(size, size); Object.assign(sun.shadow.camera, { left: -S, right: S, top: S, bottom: -S, near: 1, far: S * 4 }); sun.shadow.normalBias = 0.05; W.add(new THREE.HemisphereLight(C.sky, C.gr, C.hemi), sun, sun.target);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(1600, 1600), flatMat(C.ground)); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; W.add(ground);
    for (const p of PARKS) { const sh = new THREE.Shape(); for (let k = 0; k <= 80; k++) { const a = (k / 80) * Math.PI * 2; let q = 0; while (q < p[2] * 1.6 && inPark(p[0] + Math.cos(a) * q, p[1] + Math.sin(a) * q)) q += 0.1; const x = p[0] + Math.cos(a) * q, y = -(p[1] + Math.sin(a) * q); if (k) sh.lineTo(x, y); else sh.moveTo(x, y); } const m = new THREE.Mesh(new THREE.ShapeGeometry(sh), flatMat(C.park)); m.rotation.x = -Math.PI / 2; m.position.y = 0.012; m.receiveShadow = true; W.add(m); }
    const lay = (f: (r: (typeof ROADS)[number]) => boolean, c: string, y: number, extra: number) => { const m = new THREE.Mesh(mergeGeometries(ROADS.filter(f).map(q => ribbon(q.l, q.w + extra, y)))!, flatMat(c)); m.receiveShadow = true; W.add(m); };
    lay(() => true, C.edge, 0.02, 0.05); lay(q => q.k < 34, C.road, 0.035, 0); lay(q => q.k >= 34, C.main, 0.045, 0);
    /* Buildings and trees fill the squares between the roads. */
    const STEP = 1.18, cap: { at: P2; y: number; s: [number, number, number]; r: number; c: string }[] = [], box: { at: P2; y: number; s: [number, number, number]; r: number; c: string }[] = [], tree: { at: P2; s: number }[] = [], xs = CITY.map(p => p[0]), zs = CITY.map(p => p[1]);
    for (let i = Math.floor((Math.min(...xs) - 26) / STEP); i * STEP < Math.max(...xs) + 26; i++) for (let j = Math.floor((Math.min(...zs) - 26) / STEP); j * STEP < Math.max(...zs) + 26; j++) {
      const x = (i + 0.5 + (seed(i, j) - 0.5) * 0.2) * STEP, z = (j + 0.5 + (seed(j, i + 9) - 0.5) * 0.2) * STEP, u = seed(i * 3 + 1, j * 5 + 2), v = seed(i * 7, j * 3 + 4), [d, a] = nearRoad(x, z);
      if ((this.phone && seed(i * 11, j * 13) < 0.3) || d < 0.12 || (!insidePolygon([x, z] as LngLat, CITY as LngLat[]) && seed(i + 5, j) > 0.8)) continue;
      if (inPark(x, z)) { if (u < 0.8 && d > 0.25) tree.push({ at: [x, z], s: 0.22 + v * 0.2 }); if (v < 0.5) tree.push({ at: [x + 0.4, z + 0.35], s: 0.18 + u * 0.16 }); continue; }
      if (u < 0.13) { if (d > 0.3) tree.push({ at: [x, z], s: 0.2 + v * 0.18 }, { at: [x + 0.35, z - 0.2], s: 0.17 + u }); continue; }
      const f = Math.min(0.45, Math.max(0.14, d * 0.72)), hub = Math.max(0, ...HUBS.map(h => (1 - Math.hypot(x - h[0][0], z - h[0][1]) / h[1]) * h[2])), h = Math.min(5.2, 0.14 + v * v * 0.5 * (0.5 + noise(x * 0.12 + 4, z * 0.12)) + (u > 0.5 ? hub * (0.35 + v * 0.65) : 0)), tower = h > 1.9, w = f * (0.82 + u * 0.25) * 2, q = f * (0.82 + v * 0.25) * 2, r = d < 2.5 ? -a : 0, c = tower ? C.t[Math.floor(v * 3.99)] : C.b[Math.floor(seed(i + 2, j * 9) * 4.99)];
      box.push({ at: [x, z], y: 0, s: [w, h, q], r, c }); if (tower) cap.push({ at: [x, z], y: h - 0.01, s: [w * 0.67, h * 0.16, q * 0.67], r, c: C.b[0] }); else if (h > 0.55) cap.push({ at: [x, z], y: h - 0.01, s: [w * 0.35, 0.09, q * 0.35], r, c: C.b[3] });
    }
    const D = new THREE.Object3D(), col = new THREE.Color(), many = (g: THREE.BufferGeometry, n: number, put: (i: number) => { at: P2; c: string }) => { const m = new THREE.InstancedMesh(g, new THREE.MeshLambertMaterial(), Math.max(1, n)), at: P2[] = [], full: THREE.Matrix4[] = []; m.castShadow = m.receiveShadow = true; m.frustumCulled = false; for (let i = 0; i < n; i++) { D.rotation.set(0, 0, 0); const q = put(i); D.updateMatrix(); m.setMatrixAt(i, D.matrix); m.setColorAt(i, col.set(q.c)); at.push(q.at); full.push(D.matrix.clone()); } m.count = n; W.add(m); return { m, at, full }; };
    const bg = new RoundedBoxGeometry(1, 1, 1, 1, 0.045); bg.translate(0, 0.5, 0); const tg = new THREE.IcosahedronGeometry(1, 1); tg.translate(0, 0.95, 0);
    const lid = new THREE.BoxGeometry(1, 1, 1); lid.translate(0, 0.5, 0); const block = (l: typeof box) => (i: number) => { const b = l[i]; D.position.set(b.at[0], b.y, b.at[1]); D.rotation.set(0, b.r, 0); D.scale.set(...b.s); return { at: b.at, c: b.c }; };
    this.boxes.push(many(bg, box.length, block(box)), many(lid, cap.length, block(cap)), many(tg, tree.length, i => { const t = tree[i]; D.position.set(t.at[0], 0, t.at[1]); D.scale.set(t.s, t.s * 1.15, t.s); return { at: t.at, c: C.tree[i % 3] }; }));
    this.clear(); this.r.shadowMap.needsUpdate = true;
  }
  private lanes = ''; private open = new Set<string>(); private low = new Set<string>();
  /** Decoration never stands on a way that is drawn: small streets are not part of the model, but an ambulance may use them. */
  private makeWay(lines: P2[][]) {
    const key = lines.map(l => `${l.length}:${l[0]}:${l[l.length - 1]}`).join('|');
    if (key === this.lanes) return;
    this.lanes = key; this.open = new Set(); this.low = new Set();
    for (const l of lines) for (let i = 1; i < l.length; i++) {
      const a = l[i - 1], b = l[i], n = Math.max(1, Math.ceil(gap(a, b) / 0.25));
      for (let k = 0; k <= n; k++) for (let u = -1; u < 2; u++) for (let v = -1; v < 2; v++) this.open.add(`${Math.round((a[0] + ((b[0] - a[0]) * k) / n) * 2) + u},${Math.round((a[1] + ((b[1] - a[1]) * k) / n) * 2) + v}`);
      for (let k = 0; k <= n; k += 4) for (let u = -2; u < 3; u++) for (let v = -2; v < 3; v++) this.low.add(`${Math.round((a[0] + ((b[0] - a[0]) * k) / n) / 2) + u},${Math.round((a[1] + ((b[1] - a[1]) * k) / n) / 2) + v}`);
    }
    this.clear();
  }
  /** Makes room for the hospital models and for the ways. */
  private clear() {
    const zero = new THREE.Matrix4().makeScale(0, 0, 0), short = new THREE.Matrix4(), squash = new THREE.Matrix4(), h = [...this.homes.values()].map(g => g.position);
    for (const b of this.boxes) {
      b.at.forEach((p, i) => {
        const m = b.full[i], gone = h.some(q => Math.hypot(q.x - p[0], q.z - p[1]) < 3.6) || this.open.has(`${Math.round(p[0] * 2)},${Math.round(p[1] * 2)}`);
        if (gone) return b.m.setMatrixAt(i, zero);
        // towers beside a way would stand between the camera and the ambulance: they are drawn low, and their tops are left out
        const tall = m.elements[13] + m.elements[5];
        if (tall < 0.9 || !this.low.has(`${Math.round(p[0] / 2)},${Math.round(p[1] / 2)}`)) return b.m.setMatrixAt(i, m);
        b.m.setMatrixAt(i, m.elements[13] > 0.3 ? zero : short.copy(m).multiply(squash.makeScale(1, 0.8 / m.elements[5], 1)));
      });
      //(q => Math.hypot(q.x - p[0], q.z - p[1]) < 3.6) || this.open.has(`${Math.round(p[0] * 2)},${Math.round(p[1] * 2)}`) ? zero : b.full[i]));
      b.m.instanceMatrix.needsUpdate = true;
    }
    this.r.shadowMap.needsUpdate = true; this.busy = 2;
  }
  private hospital() { const G = new THREE.Group(), wh = new THREE.MeshLambertMaterial({ color: '#ffffff' }), bl = new THREE.MeshLambertMaterial({ color: '#5d63e9' }), red = new THREE.MeshBasicMaterial({ color: '#ee4748', fog: false }), B = (w: number, h: number, d: number, x: number, y: number, z: number, m: THREE.Material, r = 0.05) => { const q = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, r), m); q.position.set(x, y + h / 2, z); q.castShadow = q.receiveShadow = true; G.add(q); }; B(1.9, 0.62, 1.1, 0, 0.02, 0, wh); B(0.86, 1.55, 0.86, -0.2, 0.02, -0.05, wh); for (let i = 0; i < 5; i++) B(0.88, 0.1, 0.88, -0.2, 0.66 + i * 0.17, -0.05, bl, 0.02); for (let i = 0; i < 2; i++) B(1.92, 0.1, 1.12, 0, 0.18 + i * 0.2, 0, bl, 0.02); B(0.5, 0.05, 0.16, -0.2, 1.57, -0.05, red, 0.02); B(0.16, 0.05, 0.5, -0.2, 1.57, -0.05, red, 0.02); G.scale.setScalar(2.1); return G; }
  /** Paths get thinner as the camera comes closer. */
  private wide() { return Math.min(1.5, Math.max(0.42, this.cam.position.distanceTo(this.orbit.target) / 88)); }
  private drawPath(t: Live) {
    const C = this.night ? NIGHT : DAY, on = t.trip.on;
    [...t.path.children].forEach(o => wipe(o));
    t.wide = this.wide(); t.drawn = t.now;
    this.busy = 2;
    const w = (on ? 0.36 : 0.2) * t.wide, left = cut(t.line, t.now, t.km), parts = trafficParts(t.trip.traffic, t.now, t.km);
    if (on) strip(t.path, t.trail, w * 0.62, 0.07, C.done, 0.95, 1);
    if (on) strip(t.path, left, w * 1.32, 0.075, '#ffffff', this.night ? 0.18 : 1, 2);
    // red is drawn over yellow, and yellow over green, so the worst traffic always shows where two parts meet
    const rank: AheadLevel[] = ['unknown', 'clear', 'slow', 'heavy'];
    for (const p of parts) {
      const l = cut(t.line, p.a, p.b), c = this.night && p.level === 'clear' ? C.path : AHEAD_COLOR[p.level], up = rank.indexOf(p.level) * 0.004;
      if (on) for (let k = 4; k > 0; k--) strip(t.path, l, w + k * w * 0.42, 0.055 + 0.001 * k, c, 0.1, 1);
      strip(t.path, l, w, 0.09 + up, c, on ? 1 : 0.6, 3 + up);
    }
    // the rings around the ambulance show the traffic it is in now, and grey when its place is old
    const here = parts[0]?.level ?? 'unknown', ring = t.trip.old ? '#8e95bd' : this.night && here === 'clear' ? C.path : AHEAD_COLOR[here];
    t.car.traverse(o => { if (o.name === 'ring') ((o as THREE.Mesh).material as THREE.MeshBasicMaterial).color.set(ring); });
    if (on && !calm()) strip(t.path, left, w * 0.55, 0.11, '#ffffff', 0.9, 4, this.light);
  }

  setTrips(trips: CityTrip[], onPick: (id: string) => void) {
    this.pick = onPick; const round = ++this.asked;
    void this.logo.decode().catch(() => {}).then(() => document.fonts.load('700 40px "Jost Variable"')).then(() => { if (!this.dead && round === this.asked) this.sync(trips); });
  }
  private asked = 0;
  /** All ambulances share one model, so that ten of them cost no more memory than one. */
  private model() {
    if (!this.van) { this.van = ambulance(this.logo) as THREE.Group; this.van.traverse(o => { o.userData.shared = true; }); }
    return this.van.clone();
  }
  private newTrip(trip: CityTrip): Live {
    const chip = document.createElement('button'), car = this.model();
    for (const [R, o] of [[4.2, 0.7], [6, 0.35]]) {
      const m = new THREE.Mesh(new THREE.RingGeometry(R * 0.93, R, 72), new THREE.MeshBasicMaterial({ color: AHEAD_COLOR.unknown, transparent: true, opacity: o, depthWrite: false, fog: false }));
      m.rotation.x = -Math.PI / 2; m.position.y = 0.12; m.name = 'ring'; m.renderOrder = 4; car.add(m);
    }
    chip.onclick = () => this.pick(trip.id);
    this.tags.append(chip);
    const t: Live = { trip, line: [], km: 0, now: 0, at: null, turn: 0, trail: [], wide: 1, car, path: new THREE.Group(), chip, ease: 0.9, drawn: 0 };
    this.trips.set(trip.id, t); this.scene.add(car, t.path);
    return t;
  }
  private sync(trips: CityTrip[]) {
    const keep = new Set(trips.map(t => t.id));
    for (const [id, t] of this.trips) if (!keep.has(id)) { wipe(t.car); wipe(t.path); t.chip.remove(); this.trips.delete(id); }
    for (const trip of trips) {
      const t = this.trips.get(trip.id) ?? this.newTrip(trip), seen = trip.at && flat(trip.at);
      t.trip = trip; t.line = trip.line.map(flat); t.km = lengthOf(t.line); t.now = 0;
      if (seen) {
        const first = !t.at;
        this.stand(t, seen, trip.heading);
        if (first || calm()) { t.car.position.set(t.at![0], 0.1, t.at![1]); t.car.rotation.y = t.turn; }
      } else { t.at = null; t.trail = []; }
      t.car.visible = !!t.at;
      t.car.traverse(o => { if (o.name === 'ring') o.visible = trip.on; });
      t.chip.className = `mapchip${trip.on ? ' on' : ''}${trip.urgent ? ' urgent' : ''}${trip.old ? ' old' : ''}`;
      t.chip.setAttribute('aria-label', trip.label);
      t.chip.replaceChildren(...[trip.big, trip.small ?? (trip.big ? '' : trip.label.split(',')[0])].filter(Boolean).map((x, n) => { const s = document.createElement(n || !trip.big ? 'span' : 'b'); s.textContent = x!; return s; }));
      this.drawPath(t);
    }
    this.trailing(trips);
  }
  private trailing(trips: CityTrip[]) { const mine = trips.map(t => t.line.map(flat)).filter(l => l.length > 1); if (mine.length) this.makeWay([...mine, ...this.kept]); }
  private kept: P2[][] = [];
  /** Puts the vehicle where it was seen: on its road when it is close to it. */
  private stand(t: Live, seen: P2, heading?: number) {
    let at = seen;
    if (heading !== undefined) { const h = (heading * Math.PI) / 180; t.turn = Math.PI / 2 - h; }
    if (t.line.length > 1) {
      const near = nearest(t.line, seen);
      t.now = Math.min(near.along, Math.max(0, t.km - 0.3));
      const l = cut(t.line, t.now, t.now + 0.3), a = l[0] ?? t.line[0], b = l.at(-1) ?? t.line[1];
      if (near.off < 0.5) { at = t.now === near.along ? a : seen; t.turn = -Math.atan2(b[1] - a[1], b[0] - a[0]); }  // GPS is some metres off: closer than 50 m to its road, the vehicle is drawn on it
      if (t.trip.wrongWay) t.turn += Math.PI;
    }
    t.at = at;
    const last = t.trail[t.trail.length - 1];
    if (!t.trip.behind && (!last || gap(last, at) > 0.3)) t.trail.push(at);
  }
  /** A new place of a vehicle whose way stays the same: many times in a second in the simulation. */
  moveTrip(id: string, at: LngLat, heading?: number) {
    const t = this.trips.get(id);
    if (!t) return;
    t.ease = 0.16; t.trip = { ...t.trip, at, heading };
    this.stand(t, flat(at), heading);
    if (Math.abs(t.now - t.drawn) > 0.12 * Math.max(1, t.wide * 2)) this.drawPath(t);
    this.busy = 2;
  }
  /** Ways, slow and closed roads, and the road that is driven already. */
  setLines(lines: Line[], behind: LngLat[] | null) {
    this.ways.setLines(lines, (behind ?? []).map(flat), this.wide());
    this.kept = lines.filter(l => l.line.length > 1).map(l => l.line.map(flat));
    this.makeWay([...this.kept, ...[...this.trips.values()].filter(t => t.line.length > 1).map(t => t.line)]);
    this.busy = 2;
  }
  setBehind(behind: LngLat[] | null) { this.ways.setBehind((behind ?? []).map(flat), this.wide()); this.busy = 2; }
  /** A chosen place, or the end of a way that has no hospital there. */
  setGoals(points: LngLat[]) {
    this.goals.forEach(g => g.el.remove());
    this.goals = points.map(p => { const q = flat(p), el = document.createElement('span'); el.className = 'mapgoal'; el.setAttribute('aria-hidden', 'true'); this.tags.append(el); return { el, at: new THREE.Vector3(q[0], 0, q[1]) }; });
    this.busy = 2;
  }
  /** Outlines of hospital sites from the map. */
  setAreas(outlines: LngLat[][]) { [...this.areas.children].forEach(wipe); for (const l of outlines) strip(this.areas, l.map(flat), 0.05, 0.05, '#4f55e0', 0.9, 1); this.busy = 2; }
  /** Names of the big roads, some times along each. */
  private addRoads() {
    const by = new Map<string, { km: number; k: number; l: P2[] }[]>();
    for (const a of ARCS) if (a.kmh >= 28 && a.road && !/unnamed|local/i.test(a.road)) { const l = a.line.map(flat), list = by.get(a.road); if (list) list.push({ km: lengthOf(l), k: a.kmh, l }); else by.set(a.road, [{ km: lengthOf(l), k: a.kmh, l }]); }
    for (const [name, arcs] of [...by].map(([n, l]) => [n, l.sort((a, b) => b.km - a.km)] as const).sort((a, b) => b[1].reduce((s, x) => s + x.km, 0) - a[1].reduce((s, x) => s + x.km, 0)).slice(0, 26)) {
      const spots: P2[] = [];
      for (const { l, km } of arcs) { const m = cut(l, km / 2, km / 2 + 0.1)[0]; if (m && spots.length < 4 && spots.every(q => gap(q, m) > 14)) spots.push(m); }
      for (const m of spots) { const el = document.createElement('span'); el.className = 'maproad'; el.textContent = name === 'Delhi-Gurugram Expressway' ? 'NH 48' : name; this.tags.append(el); this.roads.push({ el, at: new THREE.Vector3(m[0], 0, m[1]) }); }
    }
  }
  /** Hospitals, with a model of a building beside the mapped place, and their names. */
  setHospitals(list: Spot[]) {
    const want = new Set(list.map(h => h.id)); let moved = false;
    for (const [id, g] of this.homes) if (!want.has(id)) { wipe(g); this.homes.delete(id); moved = true; }
    this.names.forEach(n => n.el.remove());
    const rank = { from: 1, to: 0, on: 0, plain: 2 };
    this.names = [...list].sort((a, b) => rank[a.tone] - rank[b.tone]).map(h => {
      const q = flat(h.at);
      if (!this.homes.has(h.id)) { const g = this.hospital(); g.position.set(q[0] + 2, 0, q[1] - 2.3); this.scene.add(g); this.homes.set(h.id, g); moved = true; }
      const el = document.createElement('button'); el.className = `mapname ${h.tone}`; const badge = document.createElement('b'); badge.textContent = h.tone === 'from' ? 'A' : h.tone === 'to' ? 'B' : 'H'; badge.setAttribute('aria-hidden', 'true'); el.append(badge, h.name); el.onclick = () => this.onHospital(h.id); this.tags.append(el);
      return { el, at: new THREE.Vector3(q[0] + 2, 4.6, q[1] - 2.3) };
    });
    if (moved) this.clear();
    this.busy = 2;
  }
  /** Names of the big junctions. They give way to every other sign. */
  private addSquares() { this.squares = JUNCTIONS.map(j => { const q = flat(j.position), el = document.createElement('span'); el.className = 'mapsquare'; el.textContent = j.name; this.tags.append(el); return { el, at: new THREE.Vector3(q[0], 0, q[1]) }; }); }
  setData(incidents: Mark[], selected: string) { this.busy = 2; this.ways.setMarks(incidents, selected); this.r.shadowMap.needsUpdate = true; }
  setNight(night: boolean) { if (night === this.night) return; this.night = night; this.busy = 2; this.build(); this.trips.forEach(t => this.drawPath(t)); }
  setView(v: '3d' | 'top') { if (v === this.view) return; this.view = v; this.following = null; this.home(); }
  focus(p: LngLat, zoom?: number) { const [x, z] = flat(p), [yaw, tilt] = this.angles(); this.following = null; this.size(); this.place(x, z, zoom ? Math.min(90, 112 / 2 ** (zoom - 13)) : 60, yaw, tilt); }
  /** Rides behind one ambulance. null lets go. */
  follow(id: string | null) { if (id === this.following) return; this.size(); this.following = id; this.reach = 1; this.busy = 2; if (!id) this.home(); }
  /** Lets go of the vehicle, and stays where the camera is. */
  release() { this.following = null; }
  move(m: Move) {
    if (this.following && (m === 'in' || m === 'out')) { this.reach = Math.min(5, Math.max(0.6, this.reach * (m === 'in' ? 0.75 : 1.33))); return; }
    this.following = null;
    if (m === 'home') { this.subject = []; return this.home(); }
    const o = this.orbit.target, v = this.cam.position.clone().sub(o), up = new THREE.Vector3(0, 1, 0);
    if (m === 'turn') v.applyAxisAngle(up, Math.PI / 4);
    else if (m === 'north') v.applyAxisAngle(up, -Math.atan2(v.x, v.z));
    else v.multiplyScalar(m === 'in' ? 0.7 : 1.4).clampLength(12, 190);
    this.goal = { to: o.clone(), pos: o.clone().add(v) };
  }

  private tick = (ms: number) => {
    if (this.dead) return;
    this.raf = requestAnimationFrame(this.tick);
    if (document.hidden) return;
    const dt = Math.min(0.4, (ms - this.last) / 1000 || 0.016), wide = this.wide();
    this.last = ms;
    if (this.ways.fit(wide)) this.busy = 2;
    for (const t of this.trips.values()) {
      const ease = 1 - Math.exp(-dt / t.ease);
      if (Math.abs(wide / t.wide - 1) > 0.15) this.drawPath(t);
      if (!t.at) continue;
      // a vehicle glides between two places it was seen at, and never past the last one
      const p = t.car.position, far = Math.hypot(t.at[0] - p.x, t.at[1] - p.z);
      if (far > 0.004) { p.set(p.x + (t.at[0] - p.x) * ease, 0.1, p.z + (t.at[1] - p.z) * ease); this.busy = 2; }
      const turn = Math.atan2(Math.sin(t.turn - t.car.rotation.y), Math.cos(t.turn - t.car.rotation.y));
      if (Math.abs(turn) > 0.004) { t.car.rotation.y += turn * ease; this.busy = 2; }
      if (this.following === t.trip.id) {
        const h = -t.car.rotation.y;
        const goal = { to: new THREE.Vector3(p.x + Math.cos(h) * 2.2, 0, p.z + Math.sin(h) * 2.2), pos: new THREE.Vector3(p.x - Math.cos(h - 0.32) * 11 * this.reach, 6.4 * this.reach, p.z - Math.sin(h - 0.32) * 11 * this.reach) };
        if (this.cam.position.distanceTo(goal.pos) > 0.03 || this.orbit.target.distanceTo(goal.to) > 0.03) this.goal = goal;
      }
    }
    if (this.goal) {
      const k = calm() ? 1 : 1 - Math.exp(-dt * 3.2);
      this.orbit.target.lerp(this.goal.to, k); this.cam.position.lerp(this.goal.pos, k); this.busy = 2;
      if (this.cam.position.distanceTo(this.goal.pos) < 0.03) this.goal = null;
    }
    this.orbit.update();
    // nothing moves: only the light on the chosen way is drawn, some times in a second, and nothing at all without one
    const lit = !calm() && (this.ways.moving || [...this.trips.values()].some(t => t.trip.on && t.line.length > 1));
    // a still map looks now and then whether a panel has opened over one of its names
    if (!this.busy && ms - this.measuredAt > 350) { const old = JSON.stringify(this.panels); this.panels = this.measure(); if (JSON.stringify(this.panels) !== old) this.busy = 1; }
    if (!this.busy && !(lit && ms - this.drawn > 80)) return;
    if (this.busy) this.busy--;
    if (lit) { const d = Math.min(0.2, (ms - this.drawn) / 1000); this.light.offset.x -= d * 0.55; this.ways.crawl(d); }
    this.drawn = ms;
    this.draw();
  };
  private draw() {
    const far = this.cam.position.distanceTo(this.orbit.target), fog = this.scene.fog as THREE.Fog;
    fog.near = far * 0.95; fog.far = far * 2 + 45;
    for (const t of this.trips.values()) t.car.scale.setScalar(Math.min(2, Math.max(0.4, far * 0.0115 * (this.el.clientWidth < 900 ? 1.7 : 1))) * (t.trip.on ? 1 : 0.7));
    this.shrink(far);
    this.ways.scale(Math.min(1, Math.max(0.3, far * 0.009)));
    this.r.render(this.scene, this.cam);
    this.signs(far);
  }
  /** Hospital models are smaller beside a near vehicle, and never stand between it and the camera. */
  private shrink(far: number) {
    const k = Math.min(1, Math.max(0.42, far / 55)), v = this.following ? this.trips.get(this.following)?.car.position : null, c = this.cam.position;
    for (const g of this.homes.values()) {
      g.scale.setScalar(2.1 * k);
      g.visible = !v || nearest([[c.x, c.z], [v.x, v.z]], [g.position.x, g.position.z]).off > 2.6 * k;
    }
  }
  private sizes = new WeakMap<HTMLElement, { of: string; box: [number, number] }>();
  /** Measured only when the words or the look of a sign change: asking the page for sizes in every picture is slow. */
  private sizeOf(el: HTMLElement): [number, number] {
    const of = `${el.className}|${el.textContent}`, old = this.sizes.get(el);
    if (old?.of === of && old.box[0]) return old.box;
    const box: [number, number] = [el.offsetWidth, el.offsetHeight];
    this.sizes.set(el, { of, box });
    return box;
  }
  /** Puts the signs where they belong. One that would cover a more important one is left out. */
  private signs(far: number) {
    if (performance.now() - this.measuredAt > 350) this.panels = this.measure();
    const w = this.el.clientWidth, h = this.el.clientHeight, taken = this.panels.map((p): [number, number, number, number] => [p.l, p.t, p.r, p.b]);
    const firm: [number, number, number, number][] = [];
    const put = (el: HTMLElement, at: THREE.Vector3, dx: number, dy: number, must = false) => {
      const left = this.free.x - this.free.w / 2 - 26, right = this.free.x + this.free.w / 2 + 26, v = at.clone().project(this.cam), x = ((v.x + 1) / 2) * w, y = ((1 - v.y) / 2) * h, [W, H] = this.sizeOf(el), inside = x > 0 && x < w;
      const l = must && inside ? Math.max(left, Math.min(right - W, x + dx * W)) : x + dx * W;
      let t = y + dy * H;
      // a sign that must be seen moves out from under a bar that would hide it, and stays above the sheet of a phone
      // (twice: out from under one bar may be under the next)
      if (must && inside) for (const p of [...this.panels, ...this.panels]) if (l < p.r && l + W > p.l && t < p.b && t + H > p.t) {
        const to = p.t > h / 2 ? p.t - 5 - H : p.b + 5;
        if (Math.abs(to - t) < H + 60) t = to;
      }
      // two reports at one place stand one above the other
      if (must) for (let n = 0; n < 4 && firm.some(b => l < b[2] && l + W > b[0] && t < b[3] && t + H > b[1]); n++) t += y < h * 0.45 ? H + 4 : -H - 4;
      const box: [number, number, number, number] = [l - 3, t - 3, l + W + 3, t + H + 3];
      const show = v.z < 1 && x > -40 && x < w + 40 && y > -20 && y < h + 20 && (must || l > 4 && l + W < w - 4 && !taken.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1]));
      el.style.visibility = show ? 'visible' : 'hidden';
      if (show) { taken.push(box); if (must) firm.push(box); el.style.transform = `translate(${l.toFixed(1)}px,${t.toFixed(1)}px)`; }
      return show;
    };
    const trips = [...this.trips.values()].sort((a, b) => Number(b.trip.on) - Number(a.trip.on));
    const chip = (t: (typeof trips)[number]) => { if (t.at) put(t.chip, t.car.position.clone().setY(t.car.scale.x * 3.4), t.trip.on ? -1.08 : 0.06, -1, t.trip.on); else t.chip.style.visibility = 'hidden'; };
    trips.filter(t => t.trip.on).forEach(chip);
    // no name lies over a vehicle
    for (const t of trips) if (t.at) { const p = t.car.position, v = p.clone().setY(t.car.scale.y * 1.2).project(this.cam), half = (t.car.scale.x * 2.6 * h) / 2 / Math.tan((this.cam.fov * Math.PI) / 360) / Math.max(1, this.cam.position.distanceTo(p)), x = ((v.x + 1) / 2) * w, y = ((1 - v.y) / 2) * h; taken.push([x - half, y - half * 0.8, x + half, y + half * 0.8]); }
    const moving = trips.some(t => t.at);
    this.goals.forEach(p => put(p.el, p.at, -0.5, -1, true));
    this.names.filter(p => !p.el.classList.contains('plain')).forEach(p => put(p.el, p.at, -0.5, -1, p.el.classList.contains('to') || !moving));
    trips.filter(t => !t.trip.on).forEach(chip);
    this.ways.pins.forEach(p => put(p.el, p.at.clone().setY(p.high ? far * 0.03 : 0), -0.5, p.high ? -1 : -0.5, true));
    // the time of another way: on it, or right beside it when that is covered. The place of the last picture is tried first, so that it does not jump
    this.ways.tags.forEach(p => { for (const at of [p.at, ...(p.spots ?? [])]) for (const dx of [-0.5, 0.1, -1.1]) if (put(p.el, at, dx, -0.5)) { p.at = at; return; } });
    this.names.filter(p => p.el.classList.contains('plain')).forEach(p => put(p.el, p.at, -0.5, -1));
    this.squares.forEach(p => { if (far > 200) p.el.style.visibility = 'hidden'; else put(p.el, p.at, -0.5, -0.5); });
    this.roads.forEach(p => put(p.el, p.at, -0.5, -0.5));
  }
  destroy() { this.dead = true; cancelAnimationFrame(this.raf); this.watch.disconnect(); this.orbit.dispose(); this.ways.destroy(); this.van?.traverse(o => { o.userData.shared = false; }); if (this.van) wipe(this.van); wipe(this.scene); this.r.dispose(); this.r.domElement.remove(); this.tags.remove(); }
}
