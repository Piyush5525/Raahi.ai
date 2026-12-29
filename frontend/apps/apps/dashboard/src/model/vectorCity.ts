import type { LngLat } from '@raahi/shared';
import { lineLength, pointAt } from '@raahi/shared';
import { AttributionControl, LngLat as Place, Map as Maplibre, type GeoJSONSource, type LayerSpecification, type MapMouseEvent, ScaleControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import 'maplibre-gl/dist/maplibre-gl.css';
import { base, FONT } from './cityStyle';
import { calm, covered, EMPTY, FEATURE_NAME, goalOf, HOME, LINE_COLOR, STATUS_COLOR, type Camera, type MapEngine, type Move, type Scene } from './engine';
import { inside, LAND } from './edge';
import { obstacles } from './labels';
import { headingOn, prepareVan, sideOf, vanPictures, vanReady } from './van';
import { Room } from './roadNames';

setWorkerUrl(workerUrl);
const SOURCES = ['areas', 'lines', 'roads', 'flow', 'reports', 'spots', 'cars'] as const, none = { type: 'FeatureCollection' as const, features: [] };
const SIDE: Record<string, [string, [number, number]]> = { below: ['top', [0, 1.75]], above: ['bottom', [0, -1.75]], right: ['left', [1.75, 0]], left: ['right', [-1.75, 0]] };
type Props = Record<string, string | number | boolean | null>;
const feature = (type: 'Point' | 'LineString', coordinates: unknown, properties: Props) => ({ type: 'Feature' as const, properties, geometry: { type, coordinates } as GeoJSON.Geometry });

/** A small picture, drawn once, twice as sharp. */
function picture(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) { const c = document.createElement('canvas'); c.width = w * 2; c.height = h * 2; const g = c.getContext('2d')!; g.scale(2, 2); draw(g); return g.getImageData(0, 0, w * 2, h * 2); }
const round = (size: number, fill: string, ring: string, sign: string, ink: string) => picture(size, size, g => { const m = size / 2; g.beginPath(); g.arc(m, m, m - 1, 0, 7); g.fillStyle = '#1d214740'; g.fill(); g.beginPath(); g.arc(m, m, m - 3, 0, 7); g.fillStyle = fill; g.fill(); g.lineWidth = 2.5; g.strokeStyle = ring; g.stroke(); g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `700 ${Math.round(size * 0.46)}px "Figtree Variable","Segoe UI",sans-serif`; g.fillText(sign, m, m + 1); });
const pill = (fill: string, edge: string) => picture(28, 24, g => { g.beginPath(); g.roundRect(1, 1, 26, 22, 7); g.fillStyle = fill; g.fill(); g.lineWidth = 1.5; g.strokeStyle = edge; g.stroke(); });
const van = (colour: string, size: number) => picture(size, size, g => { const m = size / 2, r = m - 3; g.beginPath(); g.arc(m, m, m - 1, 0, 7); g.fillStyle = '#1d214740'; g.fill(); g.beginPath(); g.arc(m, m, r, 0, 7); g.fillStyle = colour; g.fill(); g.lineWidth = 3; g.strokeStyle = '#fff'; g.stroke(); g.fillStyle = '#fff'; g.beginPath(); g.roundRect(m - r * 0.58, m - r * 0.36, r * 1.16, r * 0.72, 2.5); g.fill(); g.fillStyle = '#d93636'; g.fillRect(m - 1.4, m - r * 0.26, 2.8, r * 0.52); g.fillRect(m - r * 0.26, m - 1.4, r * 0.52, 2.8); });

/** Our own detailed map: OpenStreetMap data in tiles from our own server, drawn by MapLibre. No map company is asked, for the map or for the letters. */
export class VectorCity implements MapEngine {
  private m: Maplibre; private s: Scene = EMPTY; private ready = false; private gone = false; private night: boolean; private solid: boolean; private frame = 0; private last = 0; private sides = new Map<string, string>(); private shape = ''; private watch: ResizeObserver; private cross = document.createElement('i'); private flow: { path: [number, number][]; run: number[]; metres: number } | null = null; private wait = 0; private check = 0;
  constructor(el: HTMLElement, address: string, token: () => string | null, start: Camera, night: boolean, view: '3d' | 'top', fail: (e: unknown) => void) {
    this.night = night; this.solid = view === '3d';
    const box = document.createElement('div'); box.className = 'vector'; this.cross.className = 'cross'; el.append(box);
    this.m = new Maplibre({ container: box, style: base(night, this.solid, `${address}/v1/map/tiles/{z}/{x}/{y}`), center: start.center, zoom: start.zoom, pitch: this.solid ? 52 : 0, minZoom: 9.6, maxZoom: 19, maxPitch: 65, maxBounds: [[LAND[0], LAND[1]], [LAND[2], LAND[3]]], attributionControl: false, dragRotate: true, pixelRatio: Math.max(devicePixelRatio || 1, 1.5), fadeDuration: calm() ? 0 : 200,
      transformRequest: url => (url.includes('/v1/map/tiles/') ? { url, headers: { Authorization: `Bearer ${token() ?? ''}` } } : { url }) });
    const m = this.m; box.append(this.cross);
    // our tiles end at the border of the city: the camera never looks past it, so no empty ground is in sight
    m.setTransformCameraUpdate(next => { const v = inside(next, box.clientWidth, box.clientHeight); return { center: new Place(v.center.lng, v.center.lat), zoom: v.zoom, pitch: v.pitch }; });
    m.jumpTo({ center: start.center, zoom: start.zoom });
    m.addControl(new AttributionControl({ compact: false, customAttribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>' }), 'bottom-right'); m.addControl(new ScaleControl({ maxWidth: 90, unit: 'metric' }), 'bottom-right');
    const c = m.getCanvas(); c.setAttribute('aria-label', 'Road map. Arrow keys move it, plus and minus zoom, Shift and arrows turn it, Enter chooses the place in the middle.');
    c.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); const p = this.centre(); this.tap([p.x, p.y]); } });
    // tiles that fail once are asked for again by the map; only a map that cannot start is a failure
    let up = false; m.on('error', e => { const text = String(e.error?.message ?? ''); if (!up && /webgl|context/i.test(text)) fail(e.error); });
    m.on('style.load', () => { if (up) return; up = true; this.build(); });
    m.on('click', (e: MapMouseEvent) => this.tap([e.point.x, e.point.y]));
    m.on('mousemove', e => { const f = this.ready ? m.queryRenderedFeatures([[e.point.x - 3, e.point.y - 3], [e.point.x + 3, e.point.y + 3]], { layers: ['spot', 'end', 'report', 'bundle', 'car', 'hit'] }) : []; c.style.cursor = f.length ? 'pointer' : ''; });
    m.on('rotate', () => document.documentElement.style.setProperty('--turn', `${-m.getBearing()}deg`)); m.on('move', () => this.around()); m.on('rotateend', () => { const k = sideOf(m.getBearing()); if (k !== this.side) { this.side = k; this.show(this.s); } }); m.on('moveend', () => this.sidesNow());
    this.watch = new ResizeObserver(() => m.resize()); this.watch.observe(box);
  }
  private images() {
    const add = (id: string, d: ImageData, more: object = {}) => { if (!this.m.hasImage(id)) this.m.addImage(id, d, { pixelRatio: 2, ...more }); };
    add('shield', pill('#0b6b47', '#ffffff'), { stretchX: [[16, 40]], stretchY: [[16, 32]], content: [10, 6, 46, 42] });
    for (const [id, fill, edge] of [['name-from', '#ffffff', '#0b6b40'], ['name-to', '#ffffff', '#b3202c'], ['name-on', '#ffffff', '#4f55e0'], ['name-from-n', '#1f234c', '#5fd6a0'], ['name-to-n', '#1f234c', '#ff8d8d'], ['name-on-n', '#1f234c', '#a3a8ff']]) add(id, pill(fill, edge), { stretchX: [[16, 40]], stretchY: [[16, 32]], content: [12, 6, 44, 42] });
    for (const n of ['', '-n']) add(`metro${n}`, picture(16, 16, g => { g.beginPath(); g.roundRect(1.5, 1.5, 13, 13, 4); g.fillStyle = n ? '#8b91d8' : '#5a608f'; g.fill(); g.strokeStyle = n ? '#10132f' : '#fff'; g.lineWidth = 1.5; g.stroke(); g.fillStyle = n ? '#10132f' : '#fff'; g.font = '700 9.5px "Figtree Variable",sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('M', 8, 8.5); }));
    add('arrow', picture(14, 14, g => { g.strokeStyle = '#ffffff'; g.lineWidth = 2.6; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(4, 9.6); g.lineTo(7, 4.6); g.lineTo(10, 9.6); g.stroke(); }));
    add('h', round(30, '#ffffff', '#d93636', 'H', '#c2202e')); add('from', round(40, '#0b6b40', '#fff', 'A', '#fff')); add('to', round(40, '#b3202c', '#fff', 'B', '#fff')); add('on', round(40, '#4f55e0', '#fff', 'H', '#fff')); add('goal', round(36, '#b3202c', '#fff', '+', '#fff')); add('pin', round(34, '#4f55e0', '#fff', '+', '#fff'));
    for (const [k, s] of Object.entries({ closed: '–', partial: '!', uncertain: '?', open: '✓' })) for (const big of ['', '-big']) add(`${k}${big}`, round(big ? 38 : 29, k === 'partial' ? '#a85f00' : k === 'open' ? '#157a52' : STATUS_COLOR[k as 'open'], '#fff', s, '#fff'));
    vanPictures().forEach((p, k) => add(`van${k}`, p.data));
    add('van', van('#4a50d9', 42)); add('van-urgent', van('#b82626', 42)); add('gate', picture(12, 12, g => { g.beginPath(); g.arc(6, 6, 4, 0, 7); g.fillStyle = '#fff'; g.fill(); g.lineWidth = 2; g.strokeStyle = '#4f55e0'; g.stroke(); }));
  }
  /** What RAAHI itself shows: over the ground and the buildings, with its marks before every name of the map. */
  private build() {
    const m = this.m; this.images();
    for (const s of SOURCES) m.addSource(s, { type: 'geojson', data: none, ...(s === 'reports' ? { cluster: true, clusterRadius: 34, clusterMaxZoom: 13, clusterProperties: { worst: ['max', ['get', 'rank']] } } : {}) } as never);
    const under = 'house-name', add = (l: object, before?: string) => m.addLayer(l as LayerSpecification, before), w = (a: number, b: number) => ['interpolate', ['linear'], ['zoom'], 11, a * 0.7, 14, a, 17, b], line = (id: string, filter: unknown, colour: unknown, width: unknown, more: object = {}, source = 'lines') => add({ id, type: 'line', source, filter, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': colour, 'line-width': width, ...more } }, under);
    const tone = (...t: string[]) => ['match', ['get', 'tone'], t, true, false], and = (...f: unknown[]) => ['all', ...f], dash = (on: boolean) => ['==', ['get', 'dash'], on], own = ['get', 'color'];
    add({ id: 'area', type: 'fill', source: 'areas', filter: ['==', ['geometry-type'], 'Polygon'], minzoom: 13.5, paint: { 'fill-color': '#4f55e0', 'fill-opacity': 0.12 } }, under); add({ id: 'area-edge', type: 'line', source: 'areas', filter: ['==', ['geometry-type'], 'Polygon'], minzoom: 13.5, paint: { 'line-color': '#4f55e0', 'line-width': 1.5, 'line-dasharray': [3, 2] } }, under);
    line('trip-edge', tone('trip', 'trip-on'), '#ffffff', ['match', ['get', 'tone'], 'trip-on', 11, 6]); line('trip', tone('trip', 'trip-on'), own, ['match', ['get', 'tone'], 'trip-on', 7, 4]);
    line('other-edge', tone('other'), ['get', 'halo'], w(8, 12)); line('other', and(tone('other'), dash(false)), own, w(4.5, 8)); add({ id: 'other-dash', type: 'line', source: 'lines', filter: and(tone('other'), dash(true)), layout: { 'line-join': 'round' }, paint: { 'line-color': own, 'line-width': w(4.5, 8), 'line-dasharray': [1.8, 1.4] } }, under);
    line('main-edge', tone('main'), ['get', 'halo'], w(14, 24)); line('main-dark', tone('main'), ['get', 'deep'], w(10.5, 19)); line('main', tone('main'), own, w(7, 14)); line('done', ['==', ['geometry-type'], 'LineString'], own, w(8, 15), {}, 'cars');
    line('road', true, own, w(5, 10), { 'line-opacity': 0.95 }, 'roads');
    line('seg', tone('seg'), own, w(4, 8)); line('slow', tone('slow', 'mark'), own, w(6, 12)); line('shut', tone('closed'), own, w(8, 15)); add({ id: 'shut-dash', type: 'line', source: 'lines', filter: tone('closed'), paint: { 'line-color': '#ffffff', 'line-width': w(3, 5), 'line-dasharray': [1.2, 1.6] } }, under);
    line('report-line', ['==', ['geometry-type'], 'LineString'], own, w(6, 11), {}, 'areas');
    add({ id: 'hit', type: 'line', source: 'lines', filter: tone('main', 'other'), paint: { 'line-color': '#000', 'line-opacity': 0.001, 'line-width': 26 } }, under);
    add({ id: 'arrows', type: 'symbol', source: 'flow', layout: { 'icon-image': 'arrow', 'icon-rotate': ['get', 'turn'], 'icon-rotation-alignment': 'map', 'icon-pitch-alignment': 'map', 'icon-allow-overlap': true, 'icon-ignore-placement': true } }, under);
    // the marks: drawn over all names, and they get their room first
    add({ id: 'gate', type: 'symbol', source: 'areas', minzoom: 15.4, filter: ['==', ['geometry-type'], 'Point'], layout: { 'icon-image': 'gate', 'icon-allow-overlap': true, 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-anchor': 'top', 'text-offset': [0, 0.7], 'text-optional': true, 'text-max-width': 9 }, paint: { 'text-color': '#4f55e0', 'text-halo-color': '#ffffff', 'text-halo-width': 1.6 } });
    add({ id: 'spot', type: 'symbol', source: 'spots', filter: tone('plain'), layout: { 'icon-image': 'h', 'icon-allow-overlap': true, 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 13, 'text-max-width': 11, 'text-variable-anchor': ['top', 'bottom', 'left', 'right'], 'text-radial-offset': 1.35, 'text-justify': 'auto', 'text-optional': true, 'text-padding': 4 }, paint: { 'text-color': ['get', 'ink'], 'text-halo-color': ['get', 'halo'], 'text-halo-width': 2 } });
    add({ id: 'report', type: 'symbol', source: 'reports', filter: ['!', ['has', 'point_count']], layout: { 'icon-image': ['get', 'icon'], 'icon-allow-overlap': true, 'symbol-sort-key': ['get', 'rank'] } });
    add({ id: 'bundle', type: 'circle', source: 'reports', filter: ['has', 'point_count'], paint: { 'circle-radius': 15, 'circle-color': ['match', ['get', 'worst'], 3, STATUS_COLOR.closed, 2, '#a85f00', 1, STATUS_COLOR.uncertain, '#157a52'], 'circle-stroke-width': 3, 'circle-stroke-color': '#ffffff' } }); add({ id: 'bundle-text', type: 'symbol', source: 'reports', filter: ['has', 'point_count'], layout: { 'text-field': ['get', 'point_count_abbreviated'], 'text-font': FONT, 'text-size': 13, 'text-allow-overlap': true }, paint: { 'text-color': '#ffffff' } });
    const at = (n: 0 | 1) => ['match', ['get', 'side'], ...Object.entries(SIDE).slice(1).flatMap(([k, v]) => [k, n ? ['literal', v[1]] : v[0]]), n ? ['literal', SIDE.below[1]] : SIDE.below[0]];
    add({ id: 'end-name', type: 'symbol', source: 'spots', filter: tone('from', 'to', 'on'), layout: { 'icon-image': ['get', 'pill'], 'icon-text-fit': 'both', 'icon-text-fit-padding': [3, 7, 3, 7], 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 13.5, 'text-max-width': 40, 'text-anchor': at(0), 'text-offset': at(1), 'text-allow-overlap': true, 'icon-allow-overlap': true, 'text-padding': 0 }, paint: { 'text-color': ['get', 'ink'] } });
    add({ id: 'end', type: 'symbol', source: 'spots', filter: tone('from', 'to', 'on', 'goal', 'pin'), layout: { 'icon-image': ['get', 'tone'], 'icon-allow-overlap': true } });
    add({ id: 'car', type: 'symbol', source: 'cars', filter: ['==', ['geometry-type'], 'Point'], layout: { 'icon-image': ['get', 'icon'], 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'icon-size': ['get', 'size'] }, paint: { 'icon-opacity': ['get', 'seen'] } });
    this.ready = true; this.show(); this.beat();
    if (!vanReady()) void prepareVan().then(() => { if (!this.gone) { this.images(); this.show(); } });
  }
  private put(id: (typeof SOURCES)[number], features: GeoJSON.Feature[]) { (this.m.getSource(id) as GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features }); }
  private show(was: Scene | null = null) {
    if (!this.ready) return; const s = this.s, n = this.night, halo = n ? '#10132f' : '#ffffff';
    if (!was || was.lines !== s.lines || was.trips !== s.trips) {
      const order = { other: 0, main: 1, done: 2, slow: 3, mark: 4, seg: 5, closed: 6 } as Record<string, number>;
      this.put('lines', [...[...s.trips].filter(t => t.line.length > 1).sort((a, b) => Number(a.on) - Number(b.on)).map(t => feature('LineString', t.line, { id: t.id, tone: t.on ? 'trip-on' : 'trip', color: t.on ? '#6a70f2' : '#8e95bd', dash: false })),
        ...[...s.lines].filter(l => l.line.length > 1 && l.tone !== 'road').sort((a, b) => order[a.tone] - order[b.tone]).map(l => feature('LineString', l.line, { id: l.id, tone: l.tone, dash: !!l.dash, halo, deep: n ? '#c5c8ff' : '#262b94', color: l.color ?? (l.tone === 'main' ? (n ? '#5b62f0' : LINE_COLOR.main) : l.tone === 'other' ? (n ? '#8a92c8' : '#8a90b8') : l.tone === 'done' ? (n ? '#4a4f7d' : '#b3b8d6') : LINE_COLOR[l.tone]) }))]);
      this.put('roads', s.lines.filter(l => l.tone === 'road' && l.line.length > 1).map(l => feature('LineString', l.line, { color: l.color ?? '#9aa0c4' })));
      const main = s.lines.find(l => l.tone === 'main' && l.line.length > 1)?.line ?? s.trips.find(t => t.on && t.line.length > 1)?.line, key = main ? `${main.length}|${main[0]}|${main[main.length - 1]}|${main[main.length >> 1]}` : '';
      if (key !== this.shape) { this.shape = key; this.flow = main ? track(main) : null; this.arrows(performance.now()); }
    }
    if (!was || was.features !== s.features || was.incidents !== s.incidents || was.selected !== s.selected) {
      this.put('areas', [...(s.features?.features ?? []).map(f => ({ ...f, properties: { name: FEATURE_NAME[String(f.properties.type)] ?? '' } })) as GeoJSON.Feature[], ...s.incidents.filter(i => lineLength(i.path) > 0).map(i => feature('LineString', i.path, { color: STATUS_COLOR[i.status] }))]);
      const rank = { closed: 3, partial: 2, uncertain: 1, open: 0 };
      this.put('reports', s.incidents.map(i => feature('Point', lineLength(i.path) > 0 ? pointAt(i.path, lineLength(i.path) * 0.4) : i.path[0], { id: i.id, icon: `${i.status}${i.id === s.selected ? '-big' : ''}`, rank: rank[i.status] })));
    }
    this.put('cars', [...(s.behind && s.behind.length > 1 ? [feature('LineString', s.behind, { color: n ? '#565c94' : '#aab0d2' })] : []), ...s.trips.filter(t => t.at).map(t => feature('Point', t.at, { id: t.id, ...this.van(headingOn(t.line, t.at!, t.heading), t.urgent), ...(vanReady() ? { size: t.on ? 1.15 : 0.8 } : { size: t.on ? 1 : 0.78 }), seen: 1 })), ...(s.car ? [feature('Point', s.car.at, { id: '', ...this.van(s.car.heading ?? headingOn(s.lines.find(l => l.tone === 'main')?.line, s.car.at), false), size: vanReady() ? 1.2 : 1.08, seen: s.car.lost ? 0.45 : 1 })] : [])]);
    if (!was || was.hospitals !== s.hospitals || was.pin !== s.pin || was.trips !== s.trips || was.lines !== s.lines) { this.sides.clear(); this.sidesNow(true); }
  }
  private side = -1;
  /** The picture of the ambulance that fits its direction and the turn of the map. */
  private van(heading: number, urgent: boolean) { return { icon: vanReady() ? `van${sideOf(heading - this.m.getBearing())}` : urgent ? 'van-urgent' : 'van' }; }
  private spots() {
    const s = this.s, n = this.night, ink = n ? '#e3e6ff' : '#2c3160', halo = n ? '#10132f' : '#ffffff', goal = goalOf(s);
    this.put('spots', [...s.hospitals.map(h => feature('Point', h.at, { id: h.id, name: h.name, tone: h.tone, pill: `name-${h.tone}${n ? '-n' : ''}`, ink, halo, side: this.sides.get(h.id) ?? 'below' })), ...(goal ? [feature('Point', goal, { id: '', tone: 'goal' })] : []), ...(s.pin ? [feature('Point', s.pin, { id: '', tone: 'pin' })] : [])]);
  }
  /** The names of both ends stand on the side where they hide the least: not the route, not another mark, not a card. */
  private sidesNow(always = false) {
    if (!this.ready) return; const c = this.m.getCanvas(), box = c.getBoundingClientRect(), w = c.clientWidth, h = c.clientHeight, ends = this.s.hospitals.filter(x => x.tone !== 'plain'); let changed = always; if (!w) return;
    if (ends.length) {
      const room = new Room(w, h); for (const o of obstacles()) room.take(o.left - box.left - 3, o.top - box.top - 3, o.right - box.left + 3, o.bottom - box.top + 3, 60);
      for (const x of this.s.hospitals) { const p = this.m.project(x.at), r = x.tone === 'plain' ? 13 : 19; room.take(p.x - r, p.y - r, p.x + r, p.y + r); } for (const i of this.s.incidents) { const p = this.m.project(i.path[0]); room.take(p.x - 13, p.y - 13, p.x + 13, p.y + 13); }
      if (this.flow) { let old = null as { x: number; y: number } | null; for (const q of this.flow.path) { const p = this.m.project(q); if (old) { const n = Math.min(60, Math.ceil(Math.hypot(p.x - old.x, p.y - old.y) / 8)); for (let j = 1; j <= n; j++) { const x = old.x + ((p.x - old.x) * j) / n, y = old.y + ((p.y - old.y) * j) / n; room.take(x - 6, y - 6, x + 6, y + 6, 2); } } old = p; } }
      const g = (this.pen ??= document.createElement('canvas').getContext('2d')!); g.font = '600 13.5px "Figtree Variable","Segoe UI",sans-serif';
      for (const x of ends) {
        const p = this.m.project(x.at), half = g.measureText(x.name).width / 2 + 11; let best = 'below', least = Infinity;
        for (const [side, dx, dy] of [['below', 0, 35], ['above', 0, -35], ['right', half + 21, 0], ['left', -half - 21, 0]] as const) { const cost = room.cost(p.x + dx - half, p.y + dy - 13, p.x + dx + half, p.y + dy + 13) - (this.sides.get(x.id) === side ? 6 : 0); if (cost < least) { least = cost; best = side; } }
        const [dx, dy] = { below: [0, 35], above: [0, -35], right: [half + 21, 0], left: [-half - 21, 0] }[best]!; room.take(p.x + dx - half, p.y + dy - 13, p.x + dx + half, p.y + dy + 13); if (this.sides.get(x.id) !== best) { this.sides.set(x.id, best); changed = true; }
      }
    }
    if (changed) this.spots();
    // where the ends and the vehicle are on the screen, for the browser tests
    const d = this.m.getContainer().dataset, spot = (p: LngLat) => { const q = this.m.project(p); return `${Math.round(q.x + box.left)},${Math.round(q.y + box.top)}`; }; d.ends = ends.map(x => `${x.tone}:${spot(x.at)}:${this.sides.get(x.id)}`).join(' '); d.zoom = this.m.getZoom().toFixed(2);
  }
  private pen: CanvasRenderingContext2D | null = null;
  /** While the map moves, at most a few times a second. */
  private around() { if (!this.wait) this.wait = window.setTimeout(() => { this.wait = 0; if (!this.gone) this.sidesNow(); }, 180); }
  /** Arrows that travel along the chosen route from A to B. They stand still for people who asked for less movement. */
  private beat = () => { cancelAnimationFrame(this.frame); if (this.gone || calm()) return; this.frame = requestAnimationFrame(t => { if (this.flow && !document.hidden && t - this.last > 80) { this.last = t; this.arrows(t); } this.beat(); }); };
  private arrows(t: number) {
    const f = this.flow; if (!f) return this.put('flow', []);
    const gap = 96 * ((156543 * Math.cos(0.497)) / 2 / 2 ** this.m.getZoom()), move = calm() ? 0.5 : (t / 2600) % 1, out: GeoJSON.Feature[] = [], b = this.m.getBounds().toArray();
    let i = 1; for (let d = gap * move; d < f.metres && out.length < 90; d += gap) { while (f.run[i] < d && i < f.run.length - 1) i++; const k = (d - f.run[i - 1]) / Math.max(0.01, f.run[i] - f.run[i - 1]), p = f.path[i - 1], q = f.path[i], x = p[0] + (q[0] - p[0]) * k, y = p[1] + (q[1] - p[1]) * k; if (x < b[0][0] || x > b[1][0] || y < b[0][1] || y > b[1][1]) continue; out.push(feature('Point', [x, y], { turn: (Math.atan2((q[0] - p[0]) * 0.88, q[1] - p[1]) * 180) / Math.PI })); }
    this.put('flow', out);
  }
  private tap(p: [number, number]) {
    if (!this.ready) return; const find = (layers: string[], r: number) => this.m.queryRenderedFeatures([[p[0] - r, p[1] - r], [p[0] + r, p[1] + r]], { layers })[0];
    const car = find(['car'], 8); if (car?.properties.id) return this.s.onPick('trip', String(car.properties.id));
    const end = find(['end', 'end-name'], 4); if (end?.properties.id) return this.s.onPick('hospital', String(end.properties.id));
    const report = find(['report'], 8); if (report) return this.s.onPick('incident', String(report.properties.id));
    const many = find(['bundle'], 6); if (many) return void this.m.easeTo({ center: (many.geometry as GeoJSON.Point).coordinates as LngLat, zoom: this.m.getZoom() + 2, duration: calm() ? 0 : 500 });
    const spot = find(['spot'], 6); if (spot) return this.s.onPick('hospital', String(spot.properties.id));
    if (this.s.onLine) { const way = this.m.queryRenderedFeatures([[p[0] - 6, p[1] - 6], [p[0] + 6, p[1] + 6]], { layers: ['hit'] }).sort((a, b) => Number(a.properties.tone === 'main') - Number(b.properties.tone === 'main'))[0]; if (way) return this.s.onLine(String(way.properties.id)); }
    const l = this.m.unproject(p); this.s.onPlace([l.lng, l.lat]);
  }
  setScene(s: Scene) {
    const was = this.s; this.s = s; this.show(was);
    if (s.follow && s.car && !s.car.lost) { this.ride(s.car, !was.follow); }
    if (s.car !== was.car) { const q = s.car && this.m.project(s.car.at); this.m.getContainer().dataset.car = q ? `${q.x.toFixed(1)},${q.y.toFixed(1)}` : ''; }
    if (s.traffic && !was.traffic) s.onTraffic({ state: 'failed', at: Date.now() });
  }
  private rode = false;
  /** Like a navigation screen: the road ahead points up, the vehicle stands in the lower half. Seen from above, north stays up. */
  private ride(car: NonNullable<Scene['car']>, fresh: boolean) {
    const { h } = this.free(), [x, y] = this.offset(), now = this.m.getBearing(), solid = this.solid && car.heading !== undefined;
    const turn = solid ? ((car.heading! - now + 540) % 360) - 180 : 0; this.rode = true;
    this.m.easeTo({ center: car.at, offset: [x, y + (solid ? h * 0.12 : 0)], duration: 0, bearing: now + (fresh || calm() ? turn : turn * 0.09), ...(fresh ? { zoom: Math.max(this.m.getZoom(), solid ? 16.7 : 15.5), pitch: solid ? 60 : 0 } : {}) });
  }
  setNight(n: boolean) {
    if (n === this.night) return; this.night = n; if (!this.ready) { this.m.once('style.load', () => this.colours()); return; } this.colours();
  }
  private colours() {
    const next = base(this.night, this.solid, ''); for (const l of next.layers) { for (const [k, v] of Object.entries('paint' in l ? l.paint ?? {} : {})) this.m.setPaintProperty(l.id, k as never, v as never); if (l.id === 'station') this.m.setLayoutProperty(l.id, 'icon-image', `metro${this.night ? '-n' : ''}`); }
    this.m.setLight(next.light!); this.show();
  }
  setView(v: '3d' | 'top') {
    const solid = v === '3d'; if (solid === this.solid) return; this.solid = solid; const go = () => { this.m.setLayoutProperty('house', 'visibility', solid ? 'none' : 'visible'); this.m.setLayoutProperty('house3d', 'visibility', solid ? 'visible' : 'none'); };
    if (this.ready) go(); else this.m.once('style.load', go); const p = this.camera(); this.m.easeTo({ center: p.center, offset: this.offset(), pitch: solid ? 52 : 0, ...(solid ? {} : { bearing: 0 }), duration: calm() ? 0 : 700 });
  }
  /** The middle of the part of the map that no card covers. */
  private free() { const c = covered(), w = this.m.getCanvas().clientWidth, h = this.m.getCanvas().clientHeight; return { c, w, h }; }
  private offset(): [number, number] { const { c } = this.free(); return [(c.left - c.right) / 2, (c.top - c.bottom) / 2]; }
  private centre() { const { w, h } = this.free(), o = this.offset(); this.cross.style.left = `${w / 2 + o[0]}px`; this.cross.style.top = `${h / 2 + o[1]}px`; return { x: w / 2 + o[0], y: h / 2 + o[1] }; }
  camera(): Camera { const p = this.centre(), l = this.m.unproject([p.x, p.y]); return { center: [l.lng, l.lat], zoom: this.m.getZoom() }; }
  look(c: Camera) { this.m.easeTo({ center: c.center, zoom: c.zoom, offset: this.offset(), duration: calm() ? 0 : 700 }); }
  focus(p: LngLat, zoom = 15.6) { this.centre(); this.m.easeTo({ center: p, zoom, offset: this.offset(), duration: calm() ? 0 : 800 }); }
  fit(points: LngLat[]) {
    if (!points.length) return; if (points.length < 2) return this.focus(points[0]); this.centre();
    const { c, w, h } = this.free(), pad = { left: c.left, right: c.right, top: c.top, bottom: c.bottom }, xs = points.map(p => p[0]), ys = points.map(p => p[1]), box: [LngLat, LngLat] = [[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]], mine = ++this.check;
    this.m.fitBounds(box, { padding: pad, maxZoom: 16, bearing: this.rode ? 0 : this.m.getBearing(), pitch: this.solid ? 52 : 0, duration: calm() ? 0 : 900 }); this.rode = false;
    // seen from the side, near things need more room than far ones: go back until every point is in the free part
    let tries = 5; const look = () => { if (this.gone || mine !== this.check || !tries--) return; const out = points.some(p => { const q = this.m.project(p); return q.x < c.left - 22 || q.x > w - c.right + 22 || q.y < c.top - 22 || q.y > h - c.bottom + 22; }); if (!out) return; this.m.once('moveend', look); this.m.easeTo({ zoom: this.m.getZoom() - 0.22, around: this.m.unproject([w / 2 + (c.left - c.right) / 2, h / 2 + (c.top - c.bottom) / 2]), duration: calm() ? 0 : 160 }); };
    if (calm()) look(); else this.m.once('moveend', look);
  }
  move(m: Move) {
    const p = this.centre(), around = this.m.unproject([p.x, p.y]), t = calm() ? 0 : 350; this.check++;
    if (m === 'in' || m === 'out') this.m.easeTo({ zoom: this.m.getZoom() + (m === 'in' ? 0.8 : -0.8), around, duration: t }); else if (m === 'home') this.look(HOME); else if (m === 'north') this.m.easeTo({ bearing: 0, around, duration: t }); else this.m.easeTo({ bearing: this.m.getBearing() + 45, around, duration: t });
  }
  destroy() { this.gone = true; cancelAnimationFrame(this.frame); clearTimeout(this.wait); this.watch.disconnect(); document.documentElement.style.removeProperty('--turn'); const box = this.m.getContainer(); this.m.remove(); box.remove(); }
}
/** A line with the metres driven at each point. */
function track(path: LngLat[]) { const run = [0]; for (let i = 1; i < path.length; i++) run.push(run[i - 1] + Math.hypot((path[i][0] - path[i - 1][0]) * 97900, (path[i][1] - path[i - 1][1]) * 111320)); return { path: path as [number, number][], run, metres: run[run.length - 1] }; }
