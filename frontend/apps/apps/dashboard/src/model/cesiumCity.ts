import type { Geo, LngLat } from '@raahi/shared';
import {
  ArcType, BoundingSphere, buildModuleUrl, Cartesian2, Cartesian3, Cartographic, CesiumWidget, type Cesium3DTileset, ClassificationType, Cesium3DTileStyle, ClockRange, Color, ColorGeometryInstanceAttribute, Credit, createOsmBuildingsAsync, createWorldImageryAsync, createWorldTerrainAsync, DirectionalLight, Entity, GeometryInstance,
  GroundPolylineGeometry, GroundPolylinePrimitive, HeadingPitchRange, HeightReference, type ImageryLayer, Ion, IonWorldImageryStyle, Math as Angle, SceneTransforms, Transforms, Matrix4, PolylineColorAppearance, PolylineDashMaterialProperty, ScreenSpaceEventHandler, ScreenSpaceEventType
} from 'cesium';
import 'cesium/Build/Cesium/Widgets/CesiumWidget/CesiumWidget.css';
import { iconPath } from '../components/icons';
import { calm, covered, EMPTY, goalOf, HOME, LINE_COLOR, STATUS_COLOR, type Camera, type MapEngine, type Move, type Scene } from './engine';
import { spotHtml, untangle } from './labels';
import { at } from './marks';

(buildModuleUrl as unknown as { setBaseUrl(u: string): void }).setBaseUrl('./cesium/');
const FAR = Number.POSITIVE_INFINITY, tint = (c: string, a = 1) => Color.fromCssColorString(c).withAlpha(a);
/** Zoom as the flat maps count it, and the distance of the 3D camera that shows about as much. */
const range = (zoom: number) => 7500 * 2 ** (13.1 - zoom), zoomOf = (r: number) => 13.1 - Math.log2(Math.max(50, r) / 7500);
const pictures = new Map<string, HTMLCanvasElement>();
/** A round mark with a letter or one of our icons, drawn once. */
function picture(colour: string, sign: string, icon = '', edge = '#fff', faint = false): HTMLCanvasElement {
  const key = [colour, sign, icon, edge, faint].join(), had = pictures.get(key); if (had) return had;
  const c = document.createElement('canvas'), g = c.getContext('2d')!; c.width = c.height = 80; g.globalAlpha = faint ? 0.5 : 1;
  g.beginPath(); g.arc(40, 40, 33, 0, 7); g.fillStyle = colour; g.fill(); g.lineWidth = 7; g.strokeStyle = edge; g.stroke();
  if (sign) { g.fillStyle = '#fff'; g.font = '700 38px "Figtree Variable", "Segoe UI", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(sign, 40, 42); }
  if (icon) { g.translate(18, 18); g.scale(1.85, 1.85); g.lineWidth = 2.4; g.lineCap = g.lineJoin = 'round'; g.strokeStyle = '#fff'; g.stroke(new Path2D(icon)); }
  pictures.set(key, c); return c;
}

/** The 3D map: ground heights and buildings from Cesium ion, and our own OpenStreetMap roads. It has no traffic. */
export class CesiumCity implements MapEngine {
  private v: CesiumWidget; private box = document.createElement('div'); private credit = document.createElement('div'); private s: Scene = EMPTY; private view: '3d' | 'top' = '3d'; private gone = false; private taps: ScreenSpaceEventHandler; private followed = 0; private photo: ImageryLayer | null = null; private night = false; private names = document.createElement('div'); private spots = new Map<string, { el: HTMLButtonElement; at: LngLat }>(); private tidy = 0; private missing = new Set<string>();
  constructor(el: HTMLElement, token: string | null, roads: Promise<Geo>, note: (text: string) => void, start: Camera, off = '') {
    this.box.className = 'stage cesium'; this.credit.className = 'credit cesiumcredit'; this.names.className = 'cesiumnames'; el.append(this.box, this.names, this.credit);
    if (token) Ion.defaultAccessToken = token;
    this.v = new CesiumWidget(this.box, { baseLayer: false, creditContainer: this.credit, scene3DOnly: true, shouldAnimate: false, requestRenderMode: true, maximumRenderTimeChange: FAR });
    const v = this.v; v.clock.clockRange = ClockRange.UNBOUNDED; v.scene.globe.baseColor = tint('#e6e9f7'); v.scene.globe.depthTestAgainstTerrain = false; v.scene.msaaSamples = 4;
    // a fixed light from the south-west: with the real sun the buildings would be black in the evening
    const up = Transforms.eastNorthUpToFixedFrame(Cartesian3.fromDegrees(...HOME.center)); v.scene.light = new DirectionalLight({ direction: Cartesian3.normalize(Matrix4.multiplyByPointAsVector(up, new Cartesian3(0.5, 0.6, -0.9), new Cartesian3()), new Cartesian3()), intensity: 2.2 });
    v.scene.postRender.addEventListener(() => this.pinNames()); v.camera.moveEnd.addEventListener(() => this.untangle());
    v.scene.screenSpaceCameraController.maximumZoomDistance = 60000; v.scene.screenSpaceCameraController.minimumZoomDistance = 120;
    v.creditDisplay.addStaticCredit(new Credit('<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>', true));
    this.look(start);
    this.taps = new ScreenSpaceEventHandler(v.scene.canvas); this.taps.setInputAction((e: { position: Cartesian2 }) => this.tap(e.position), ScreenSpaceEventType.LEFT_CLICK);
    void Promise.all([roads, GroundPolylinePrimitive.initializeTerrainHeights()]).then(([g]) => { if (!this.gone) this.roads(g); }).catch(() => note('The roads could not be drawn on the 3D map.'));
    // each part comes by itself: one that fails is named, and the others stay
    const failed = (what: string) => { if (this.gone || this.missing.has(what)) return; this.missing.add(what); note(`Cesium ion did not send: ${[...this.missing].join(', ')}. Roads and marks still work; OpenStreetMap (2D) is the simple map.`); }, use = <T,>(p: Promise<T>, what: string, f: (x: T) => void) => void p.then(x => { if (!this.gone) { f(x); v.scene.requestRender(); } }).catch(() => failed(what));
    if (off) return; // nothing is asked from Cesium ion: flat ground, our own roads and marks
    if (!token) { failed('ground heights'); failed('aerial pictures'); failed('buildings'); return; }
    use(createWorldTerrainAsync(), 'ground heights', t => { v.terrainProvider = t; });
    use(createWorldImageryAsync({ style: IonWorldImageryStyle.AERIAL }), 'aerial pictures', p => { let bad = 0; p.errorEvent.addEventListener(() => { if (++bad === 8) failed('some aerial pictures'); }); this.photo = v.imageryLayers.addImageryProvider(p, 0); this.setNight(this.night); });
    use(createOsmBuildingsAsync(), 'buildings', (h: Cesium3DTileset) => { h.maximumScreenSpaceError = 12; h.style = new Cesium3DTileStyle({ color: "color('#f3f1ec')" }); v.scene.primitives.add(h); });
  }
  /** The names lie over the picture as text of the page: they stay sharp, can be read out, and keep clear of the cards. */
  private pinNames() {
    const v = this.v; for (const { el, at: p } of this.spots.values()) { const c = Cartesian3.fromDegrees(p[0], p[1], v.scene.globe.getHeight(Cartographic.fromDegrees(p[0], p[1])) ?? 215), q = SceneTransforms.worldToWindowCoordinates(v.scene, c); el.style.display = q ? '' : 'none'; if (q) el.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px) translate(-50%,-50%)`; }
    clearTimeout(this.tidy); this.tidy = window.setTimeout(() => this.untangle(), 160);
  }
  private untangle() { if (!this.gone) untangle(this.names); }
  private hospitals(list: Scene['hospitals']) {
    const keep = new Set(list.map(h => h.id)); for (const [id, x] of this.spots) if (!keep.has(id)) { x.el.remove(); this.spots.delete(id); }
    for (const h of list) {
      let x = this.spots.get(h.id); if (!x) { const el = document.createElement('button'); el.className = 'spotbox'; el.addEventListener('click', () => this.s.onPick('hospital', h.id)); this.names.append(el); this.spots.set(h.id, x = { el, at: h.at }); }
      x.at = h.at; x.el.setAttribute('aria-label', h.name); x.el.style.zIndex = h.tone === 'plain' ? '1' : '2'; const html = `<div class="gm mid spot ${h.tone}">${spotHtml(h)}</div>`; if (x.el.dataset.html !== html) { x.el.innerHTML = html; x.el.dataset.html = html; }
    }
  }
  private roads(g: Geo) {
    const width: Record<string, number> = { motorway: 5, trunk: 5, primary: 4, secondary: 2.5, tertiary: 1.5 };
    const parts = g.features.flatMap(f => { const w = width[String(f.properties.kind)]; if (!w) return []; const all = (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) as LngLat[][];
      return all.filter(l => l.length > 1).map(l => new GeometryInstance({ geometry: new GroundPolylineGeometry({ positions: Cartesian3.fromDegreesArray(l.flat()), width: w, arcType: ArcType.GEODESIC }), attributes: { color: ColorGeometryInstanceAttribute.fromColor(tint(w > 3 ? '#ffd27a' : '#ffffff', w > 3 ? 0.8 : 0.5)) } })); });
    this.v.scene.groundPrimitives.add(new GroundPolylinePrimitive({ geometryInstances: parts, appearance: new PolylineColorAppearance() }), 0); this.v.scene.requestRender();
  }
  private tap(p: Cartesian2) {
    const v = this.v, id = v.scene.drillPick(p, 10).filter((x: { id?: unknown }) => x.id instanceof Entity).map((x: { id: Entity }) => String(x.id.id)).find((x: string) => /^(hospital|incident|trip):/.test(x));
    if (id) { const n = id.indexOf(':'); return this.s.onPick(id.slice(0, n) as 'hospital', id.slice(n + 1)); }
    const ray = v.camera.getPickRay(p), hit = ray && v.scene.globe.pick(ray, v.scene); if (!hit) return; const c = v.scene.globe.ellipsoid.cartesianToCartographic(hit); this.s.onPlace([Angle.toDegrees(c.longitude), Angle.toDegrees(c.latitude)]);
  }
  setScene(s: Scene) {
    this.s = s; const e = this.v.entities; e.suspendEvents(); e.removeAll();
    const line = (id: string, l: LngLat[], colour: string, width: number, z: number, dash = false) => { if (l.length > 1) e.add({ id, polyline: { positions: Cartesian3.fromDegreesArray(l.flat()), width, clampToGround: true, zIndex: z, material: dash ? new PolylineDashMaterialProperty({ color: tint(colour), dashLength: 18 }) : tint(colour) } }); };
    const mark = (id: string, p: LngLat, image: HTMLCanvasElement, size: number) => e.add({ id, position: Cartesian3.fromDegrees(p[0], p[1]), billboard: { image: image as unknown as string, width: size, height: size, heightReference: HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: FAR } });
    for (const f of s.features?.features ?? []) if (f.geometry.type === 'Polygon') { const ring = Cartesian3.fromDegreesArray((f.geometry.coordinates as LngLat[][])[0].flat()); e.add({ id: `area:${String(f.properties.id)}`, polygon: { hierarchy: ring as never, material: tint('#4f55e0', 0.22), classificationType: ClassificationType.TERRAIN } }); }
    for (const t of [...s.trips].sort((a, b) => Number(a.on) - Number(b.on))) line(`way:${t.id}`, t.line, t.on ? '#0fa968' : '#8e95bd', t.on ? 9 : 5, t.on ? 2 : 1);
    const order = ['other', 'main', 'slow', 'mark', 'seg', 'closed']; for (const l of s.lines) line(`line:${l.id}`, l.line, l.color ?? LINE_COLOR[l.tone], l.tone === 'other' ? 5 : 10, 3 + order.indexOf(l.tone), l.tone === 'closed');
    for (const i of s.incidents) { line(`road:${i.id}`, i.path, STATUS_COLOR[i.status], 8, 12); mark(`incident:${i.id}`, at(i), picture(STATUS_COLOR[i.status], '', iconPath(i.status), i.id === s.selected ? '#ffc93c' : '#fff'), i.id === s.selected ? 46 : 34); }
    this.hospitals(s.hospitals);
    for (const t of s.trips) if (t.at) mark(`trip:${t.id}`, t.at, picture(t.urgent ? '#b82626' : '#4a50d9', '', iconPath('ambulance')), t.on ? 44 : 34);
    if (s.car) mark('car', s.car.at, picture('#4a50d9', '', iconPath('ambulance'), '#fff', s.car.lost), 46);
    const goal = goalOf(s); if (goal) mark('goal', goal, picture('#d93636', '+'), 34); if (s.pin) mark('pin', s.pin, picture('#d93636', '+'), 36);
    e.resumeEvents(); if (s.traffic) s.onTraffic({ state: 'failed', at: Date.now() });
    if (s.follow && s.car && !s.car.lost && Date.now() - this.followed > 900) { this.followed = Date.now(); this.focus(s.car.at, Math.max(this.camera().zoom, 15)); }
    this.v.scene.requestRender();
  }
  /** Look at a place from a distance, with the place in the free part of the screen. */
  private aim(p: LngLat, far: number, duration = calm() ? 0 : 1.4, radius = 0) {
    const pitch = this.view === 'top' ? -89.9 : -50, w = this.box.clientWidth, h = this.box.clientHeight, c = covered(), perPixel = (2 * far * Math.tan((this.v.camera.frustum as { fovy?: number }).fovy! / 2)) / Math.max(1, h);
    // the camera looks at the middle of the screen, so its aim is moved by as much as the free part lies off the middle
    const east = ((c.right - c.left) / 2) * perPixel, north = ((c.top - c.bottom) / 2) * perPixel / Math.max(0.5, Math.sin(Angle.toRadians(-pitch))), to = Cartesian3.fromDegrees(p[0] + (w >= 900 ? east : 0) / 97800, p[1] + north / 111320, 215);
    this.v.camera.flyToBoundingSphere(new BoundingSphere(to, radius), { duration, offset: new HeadingPitchRange(0, Angle.toRadians(pitch), far), complete: () => this.v.scene.requestRender() });
  }
  setNight(n: boolean) { this.night = n; if (this.photo) { this.photo.brightness = n ? 0.42 : 1.05; this.photo.saturation = 0.75; } this.v.scene.globe.baseColor = tint(n ? '#23274f' : '#e6e9f7'); this.v.scene.requestRender(); }
  setView(v: '3d' | 'top') { if (v === this.view) return; const c = this.camera(); this.view = v; this.look(c); }
  focus(p: LngLat, zoom = 15.6) { this.aim(p, range(zoom)); }
  fit(points: LngLat[]) {
    if (!points.length) return; const xs = points.map(p => p[0]), ys = points.map(p => p[1]), a = [Math.min(...xs), Math.max(...xs)], b = [Math.min(...ys), Math.max(...ys)], c = covered(), w = this.box.clientWidth, h = this.box.clientHeight;
    const wide = ((a[1] - a[0]) * 97800) / Math.max(0.2, (w - c.left - c.right) / w), tall = ((b[1] - b[0]) * 111320) / Math.max(0.2, (h - c.top - c.bottom) / h); this.aim([(a[0] + a[1]) / 2, (b[0] + b[1]) / 2], Math.max(900, 1.15 * Math.max(tall, wide * (h / w)) / (2 * Math.tan((this.v.camera.frustum as { fovy?: number }).fovy! / 2))));
  }
  private middle(): Cartesian3 | undefined { const c = this.v.scene.canvas, ray = this.v.camera.getPickRay(new Cartesian2(c.clientWidth / 2, c.clientHeight / 2)); return (ray && this.v.scene.globe.pick(ray, this.v.scene)) ?? this.v.camera.pickEllipsoid(new Cartesian2(c.clientWidth / 2, c.clientHeight / 2)); }
  camera(): Camera { const m = this.middle(); if (!m) return HOME; const c = this.v.scene.globe.ellipsoid.cartesianToCartographic(m); return { center: [Angle.toDegrees(c.longitude), Angle.toDegrees(c.latitude)], zoom: Math.min(18, Math.max(10, zoomOf(Cartesian3.distance(m, this.v.camera.positionWC)))) }; }
  look(c: Camera) { this.v.camera.flyToBoundingSphere(new BoundingSphere(Cartesian3.fromDegrees(c.center[0], c.center[1], 215), 0), { duration: 0, offset: new HeadingPitchRange(0, Angle.toRadians(this.view === 'top' ? -89.9 : -50), range(c.zoom)) }); this.v.scene.requestRender(); }
  move(m: Move) {
    const cam = this.v.camera, mid = this.middle(), far = mid ? Cartesian3.distance(mid, cam.positionWC) : 5000;
    if (m === 'in') cam.zoomIn(far * 0.4); else if (m === 'out') cam.zoomOut(far * 0.6); else if (m === 'home') this.look(HOME);
    else if (mid) cam.flyToBoundingSphere(new BoundingSphere(mid, 0), { duration: calm() ? 0 : 0.8, offset: new HeadingPitchRange(cam.heading + Angle.toRadians(45), cam.pitch, far) });
    this.v.scene.requestRender();
  }
  destroy() { this.gone = true; clearTimeout(this.tidy); this.taps.destroy(); this.v.destroy(); this.box.remove(); this.names.remove(); this.credit.remove(); }
}
