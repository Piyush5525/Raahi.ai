import { CITY_BOUNDARY, type LngLat } from '@raahi/shared';
import type { Feature, FeatureCollection } from 'geojson';
import mapboxgl from 'mapbox-gl';
import { iconPath } from '../components/icons';
import { calm, covered, EMPTY, goalOf, FEATURE_NAME, HOME, LINE_COLOR, STATUS_COLOR, TRAFFIC_COLOR, type Camera, type Coverage, type MapEngine, type Move, type Scene } from './engine';
import { AMBULANCE, at, GOAL } from './marks';

const CAMERA = { ...HOME, pitch: 52, bearing: -20 };
const none: FeatureCollection = { type: 'FeatureCollection', features: [] };
const lineOf = (coordinates: LngLat[], properties = {}): Feature => ({ type: 'Feature', properties, geometry: { type: 'LineString', coordinates } });
const pointOf = (at: LngLat, properties = {}): Feature => ({ type: 'Feature', properties, geometry: { type: 'Point', coordinates: at } });
const TRAFFIC = ['traffic', 'traffic-closed'];
/** Mapbox Standard: real 3D buildings, day and night light, scroll to zoom, drag to move, right-drag to turn. */
export class MapboxCity implements MapEngine {
  private map: mapboxgl.Map; private pins = new Map<string, mapboxgl.Marker>(); private cars = new Map<string, mapboxgl.Marker>(); private one: Record<string, mapboxgl.Marker | null> = {};
  private s: Scene = EMPTY; private ready = false; private view: '3d' | 'top' = '3d'; private night: boolean; private watch: ResizeObserver; private feed = ''; private followed = 0;
  constructor(el: HTMLElement, token: string, night: boolean, onFail: (why: string) => void, start: Camera = HOME) {
    if (!mapboxgl.supported()) throw new Error('This browser cannot draw the 3D map.');
    this.night = night;
    this.map = new mapboxgl.Map({ accessToken: token, container: el, style: 'mapbox://styles/mapbox/standard', config: { basemap: { lightPreset: night ? 'night' : 'day', theme: 'faded', showPointOfInterestLabels: false, showTransitLabels: false } }, ...CAMERA, ...start, minZoom: 9.5, maxBounds: [[76.6, 28.1], [77.5, 28.8]], antialias: true });
    this.map.on('error', ev => {
      const e = ev as unknown as { error: { status?: number }; sourceId?: string }, st = e.error.status;
      if (e.sourceId === 'traffic') return this.tell('failed');
      if (!this.ready || st === 401 || st === 403) onFail(st === 401 || st === 403 ? 'Mapbox did not accept the key.' : 'The Mapbox map could not load.');
    });
    this.map.on('webglcontextlost', () => onFail('The 3D map stopped working on this computer.'));
    this.map.on('style.load', () => { this.build(); this.ready = true; this.draw(EMPTY); });
    this.map.on('click', e => this.click(e));
    this.map.on('idle', () => { if (this.s.traffic && this.feed !== 'failed') this.tell(this.map.queryRenderedFeatures({ layers: TRAFFIC } as never).length ? 'shown' : 'nothing'); });
    this.watch = new ResizeObserver(() => { this.map.resize(); this.pad(); }); this.watch.observe(el);
    this.pad();
  }
  private tell(state: 'loading' | 'shown' | 'nothing' | 'failed') { this.feed = state; this.s.onTraffic({ state, at: Date.now() }); }
  private build() {
    const m = this.map, round = { 'line-cap': 'round', 'line-join': 'round' } as const, lit = { 'line-emissive-strength': 1 };
    m.addSource('city', { type: 'geojson', data: lineOf([...CITY_BOUNDARY, CITY_BOUNDARY[0]]) });
    for (const id of ['areas', 'roads', 'lines', 'trips', 'gates']) m.addSource(id, { type: 'geojson', data: none });
    m.addSource('hospitals', { type: 'geojson', data: none, cluster: true, clusterRadius: 42, clusterMaxZoom: 10 });
    m.addLayer({ id: 'areas', type: 'fill', source: 'areas', slot: 'bottom', minzoom: 13, paint: { 'fill-color': '#4f55e0', 'fill-opacity': 0.13, 'fill-emissive-strength': 1 } });
    m.addLayer({ id: 'areas-edge', type: 'line', source: 'areas', slot: 'middle', minzoom: 13, paint: { 'line-color': '#4f55e0', 'line-width': 2, 'line-dasharray': [2, 1.5], ...lit } });
    m.addLayer({ id: 'roads', type: 'line', source: 'roads', slot: 'middle', layout: round, paint: { 'line-color': ['get', 'color'], 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 4, 16, 12], ...lit } });
    m.addLayer({ id: 'trips-edge', type: 'line', source: 'trips', slot: 'middle', layout: round, paint: { 'line-color': '#ffffff', 'line-width': ['case', ['get', 'on'], 12, 7], ...lit } });
    m.addLayer({ id: 'trips', type: 'line', source: 'trips', slot: 'middle', layout: round, paint: { 'line-color': ['case', ['get', 'on'], '#0fa968', '#8e95bd'], 'line-width': ['case', ['get', 'on'], 8, 4], ...lit } });
    m.addLayer({ id: 'lines-edge', type: 'line', source: 'lines', slot: 'middle', layout: round, paint: { 'line-color': '#ffffff', 'line-width': ['match', ['get', 'tone'], 'other', 7, 'seg', 0, 14], ...lit } });
    m.addLayer({ id: 'lines', type: 'line', source: 'lines', slot: 'middle', layout: round, paint: { 'line-color': ['get', 'color'], 'line-width': ['match', ['get', 'tone'], 'other', 4, 'seg', 5, 10], ...lit } });
    m.addLayer({ id: 'closed', type: 'line', source: 'lines', slot: 'middle', filter: ['==', ['get', 'tone'], 'closed'], paint: { 'line-color': '#ffffff', 'line-width': 3, 'line-dasharray': [1, 1.4], ...lit } });
    m.addLayer({ id: 'clusters', type: 'circle', source: 'hospitals', slot: 'top', filter: ['has', 'point_count'], paint: { 'circle-radius': 20, 'circle-color': '#d93636', 'circle-stroke-color': '#fff', 'circle-stroke-width': 3, 'circle-emissive-strength': 1 } });
    m.addLayer({ id: 'cluster-count', type: 'symbol', source: 'hospitals', slot: 'top', filter: ['has', 'point_count'], layout: { 'text-field': ['get', 'point_count_abbreviated'], 'text-size': 15, 'text-allow-overlap': true }, paint: { 'text-color': '#fff', 'text-emissive-strength': 1 } });
    m.addLayer({ id: 'hospitals', type: 'circle', source: 'hospitals', slot: 'top', filter: ['!', ['has', 'point_count']], paint: { 'circle-radius': ['match', ['get', 'tone'], 'plain', 12, 17], 'circle-color': ['match', ['get', 'tone'], 'from', '#0b7a49', 'to', '#d93636', 'on', '#4f55e0', '#d93636'], 'circle-stroke-color': '#fff', 'circle-stroke-width': 3, 'circle-emissive-strength': 1 } });
    m.addLayer({ id: 'hospital-mark', type: 'symbol', source: 'hospitals', slot: 'top', filter: ['!', ['has', 'point_count']], layout: { 'text-field': ['match', ['get', 'tone'], 'from', 'A', 'to', 'B', 'H'], 'text-size': 14, 'text-allow-overlap': true, 'text-ignore-placement': true }, paint: { 'text-color': '#fff', 'text-emissive-strength': 1 } });
    m.addLayer({ id: 'hospital-name', type: 'symbol', source: 'hospitals', slot: 'top', minzoom: 11.4, filter: ['!', ['has', 'point_count']], layout: { 'text-field': ['get', 'name'], 'text-size': 14, 'text-max-width': 9, 'text-variable-anchor': ['top', 'bottom', 'left', 'right'], 'text-radial-offset': 1.5, 'text-justify': 'auto', 'symbol-sort-key': ['match', ['get', 'tone'], 'plain', 1, 0] }, paint: { 'text-color': '#1d2147', 'text-halo-color': '#fff', 'text-halo-width': 2, 'text-emissive-strength': 1 } });
    m.addLayer({ id: 'gates', type: 'circle', source: 'gates', slot: 'top', minzoom: 15.5, paint: { 'circle-radius': 7, 'circle-color': '#fff', 'circle-stroke-color': ['case', ['get', 'foot'], '#5b6088', '#ee9b1d'], 'circle-stroke-width': 4, 'circle-emissive-strength': 1 } });
    m.addLayer({ id: 'gate-name', type: 'symbol', source: 'gates', slot: 'top', minzoom: 16.3, layout: { 'text-field': ['get', 'label'], 'text-size': 12, 'text-max-width': 10, 'text-variable-anchor': ['bottom', 'top', 'left', 'right'], 'text-radial-offset': 1 }, paint: { 'text-color': '#1d2147', 'text-halo-color': '#fff', 'text-halo-width': 2, 'text-emissive-strength': 1 } });
    for (const id of ['hospitals', 'clusters']) { m.on('mouseenter', id, () => { m.getCanvas().style.cursor = 'pointer'; }); m.on('mouseleave', id, () => { m.getCanvas().style.cursor = ''; }); }
  }
  private click(e: mapboxgl.MapMouseEvent) {
    if (!this.ready) return;
    const hit = this.map.queryRenderedFeatures(e.point, { layers: ['hospitals', 'clusters'] })[0], at = hit?.geometry.type === 'Point' ? (hit.geometry.coordinates as LngLat) : null;
    if (at && hit.properties?.cluster_id !== undefined) (this.map.getSource('hospitals') as mapboxgl.GeoJSONSource).getClusterExpansionZoom(hit.properties.cluster_id as number, (bad, zoom) => { if (!bad && zoom) this.map.easeTo({ center: at, zoom: zoom + 0.6 }); });
    else if (at) this.s.onPick('hospital', String(hit.properties?.id));
    else this.s.onPlace([e.lngLat.lng, e.lngLat.lat]);
  }
  /** Keep the subject clear of the side cards. */
  private pad() { this.map.setPadding(covered()); }
  camera() { const c = this.map.getCenter(); return { center: [c.lng, c.lat] as LngLat, zoom: this.map.getZoom() }; }
  look(c: Camera) { this.map.jumpTo(c); }
  private put(id: string, features: Feature[]) { (this.map.getSource(id) as mapboxgl.GeoJSONSource).setData({ type: 'FeatureCollection', features }); }
  setScene(s: Scene) { const old = this.s; this.s = s; if (this.ready) this.draw(old); }
  private draw(old: Scene) {
    const s = this.s, first = old === EMPTY;
    if (first || s.features !== old.features) {
      const all = (s.features?.features ?? []) as unknown as Feature[], gate = (f: Feature) => String(f.properties?.kind).includes('gate') || f.geometry.type === 'Point';
      this.put('areas', all.filter(f => !gate(f) && f.geometry.type !== 'LineString'));
      this.put('gates', all.filter(gate).map(f => ({ ...f, properties: { ...f.properties, foot: !!f.properties?.on_foot_only, label: `${FEATURE_NAME[String(f.properties?.kind)] ?? 'Gate'}, not verified` } })));
    }
    if (first || s.hospitals !== old.hospitals) this.put('hospitals', s.hospitals.map(h => pointOf(h.at, { id: h.id, name: h.name, tone: h.tone })));
    if (first || s.lines !== old.lines) this.put('lines', [...s.lines].sort((a, b) => ORDER.indexOf(a.tone) - ORDER.indexOf(b.tone)).filter(l => l.line.length > 1).map(l => lineOf(l.line, { tone: l.tone, color: l.color ?? LINE_COLOR[l.tone] })));
    if (first || s.incidents !== old.incidents || s.selected !== old.selected) this.drawIncidents();
    if (first || s.trips !== old.trips) this.drawTrips();
    if (first || s.car !== old.car) this.single('car', s.car?.at ?? null, `car on ${s.car?.lost ? 'lost' : ''}`, AMBULANCE, 'center');
    if (first || s.pin !== old.pin) this.single('pin', s.pin, 'goal', GOAL, 'bottom');
    if (first ? s.traffic : s.traffic !== old.traffic) this.drawTraffic();
    if (s.follow && s.car && !s.car.lost && Date.now() - this.followed > 900) { this.followed = Date.now(); this.map.easeTo({ center: s.car.at, zoom: Math.max(this.map.getZoom(), 14.6), duration: calm() ? 0 : 900, easing: t => t }); }
  }
  private single(key: string, at: LngLat | null, name: string, html: string, anchor: 'center' | 'bottom') {
    if (!at) { this.one[key]?.remove(); this.one[key] = null; return; }
    let m = this.one[key];
    if (!m) { const d = document.createElement('div'); d.innerHTML = html; m = this.one[key] = new mapboxgl.Marker({ element: d, anchor }).setLngLat(at).addTo(this.map); }
    m.setLngLat(at); const el = m.getElement(); for (const c of [...el.classList]) if (!c.startsWith('mapboxgl')) el.classList.remove(c); el.classList.add(...name.split(' ').filter(Boolean));
  }
  private drawIncidents() {
    this.put('roads', this.s.incidents.map(i => lineOf(i.path, { color: STATUS_COLOR[i.status] })));
    const keep = new Set(this.s.incidents.map(i => i.id));
    for (const [id, m] of this.pins) if (!keep.has(id)) { m.remove(); this.pins.delete(id); }
    for (const i of this.s.incidents) {
      let m = this.pins.get(i.id);
      if (!m) { const b = document.createElement('button'); b.addEventListener('click', e => { e.stopPropagation(); this.s.onPick('incident', i.id); this.focus(at(i)); }); m = new mapboxgl.Marker({ element: b, anchor: 'bottom' }).setLngLat(at(i)).addTo(this.map); this.pins.set(i.id, m); }
      m.setLngLat(at(i)); const el = m.getElement();
      el.classList.add('pin'); for (const s of Object.keys(STATUS_COLOR)) el.classList.toggle(s, s === i.status);
      el.classList.toggle('on', i.id === this.s.selected); el.classList.toggle('needs', i.needsReview);
      el.setAttribute('aria-label', `${i.road}, ${i.status}`);
      el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="${iconPath(i.status)}"/></svg>`;
    }
  }
  private drawTrips() {
    const trips = this.s.trips;
    this.put('trips', [...trips].sort((a, b) => Number(a.on) - Number(b.on)).filter(t => t.line.length > 1).map(t => lineOf(t.line, { on: t.on })));
    const live = new Set(trips.filter(t => t.at).map(t => t.id));
    for (const [id, m] of this.cars) if (!live.has(id)) { m.remove(); this.cars.delete(id); }
    for (const t of trips) {
      if (!t.at) continue;
      let m = this.cars.get(t.id);
      if (!m) { const b = document.createElement('button'); b.innerHTML = AMBULANCE; b.addEventListener('click', e => { e.stopPropagation(); this.s.onPick('trip', t.id); }); m = new mapboxgl.Marker({ element: b }).setLngLat(t.at).addTo(this.map); this.cars.set(t.id, m); }
      m.setLngLat(t.at); const el = m.getElement(); el.classList.add('car'); el.classList.toggle('on', t.on); el.classList.toggle('urgent', t.urgent); el.setAttribute('aria-label', t.label);
    }
    this.single('goal', goalOf(this.s), 'goal', GOAL, 'bottom');
  }
  /** Live traffic as Mapbox gives it. A road without a colour is a road without information. The tiles are asked for again by themselves when they run out (about every 90 seconds). */
  private drawTraffic() {
    const m = this.map;
    if (!this.s.traffic) { for (const id of TRAFFIC) if (m.getLayer(id)) m.removeLayer(id); if (m.getSource('traffic')) m.removeSource('traffic'); this.feed = ''; return; }
    this.tell('loading');
    m.addSource('traffic', { type: 'vector', url: 'mapbox://mapbox.mapbox-traffic-v1' });
    // a positive offset puts each direction on its own side; the lines of countries that drive on the left are already turned round for it
    const main = ['match', ['get', 'class'], ['motorway', 'trunk', 'primary', 'motorway_link', 'trunk_link'], 1.5, 1], width = (k: number) => ['interpolate', ['linear'], ['zoom'], 10, ['*', 1.4 * k, main], 14, ['*', 3 * k, main], 18, ['*', 7 * k, main]] as never, offset = ['interpolate', ['linear'], ['zoom'], 11, 1, 14, 3, 18, 9] as never;
    m.addLayer({ id: 'traffic', type: 'line', source: 'traffic', 'source-layer': 'traffic', slot: 'middle', filter: ['all', ['has', 'congestion'], ['!=', ['get', 'closed'], 'yes'], ['step', ['zoom'], ['!', ['in', ['get', 'class'], ['literal', SMALL]]], 15.5, true]] as never, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['match', ['get', 'congestion'], 'low', TRAFFIC_COLOR.low, 'moderate', TRAFFIC_COLOR.moderate, 'heavy', TRAFFIC_COLOR.heavy, 'severe', TRAFFIC_COLOR.severe, TRAFFIC_COLOR.none], 'line-width': width(1), 'line-offset': offset, 'line-emissive-strength': 1 } }, 'trips-edge');
    m.addLayer({ id: 'traffic-closed', type: 'line', source: 'traffic', 'source-layer': 'traffic', slot: 'middle', filter: ['==', ['get', 'closed'], 'yes'], paint: { 'line-color': TRAFFIC_COLOR.closed, 'line-width': width(1.5), 'line-offset': offset, 'line-dasharray': [1, 0.8], 'line-emissive-strength': 1 } }, 'trips-edge');
  }
  /**
   * By length: every 25 m of main road in view is known if a coloured line lies within 15 m and runs in the same line (either direction).
   * Only from close by: from far away Mapbox leaves roads and bends out, so that a share would mean nothing. Looked at once and not kept.
   */
  coverage(roads: LngLat[][]): Coverage | null {
    if (this.map.getZoom() < 13 || !this.s.traffic || this.feed === 'failed') return null;
    const near = new Map<string, [number, number, number][]>(), size = 0.0002, key = (p: number[], x = 0, y = 0) => `${Math.floor(p[0] / size) + x},${Math.floor(p[1] / size) + y}`;
    for (const f of this.map.queryRenderedFeatures({ layers: TRAFFIC } as never)) {
      if (f.properties?.closed !== 'yes' && !['low', 'moderate', 'heavy', 'severe'].includes(String(f.properties?.congestion))) continue;
      for (const l of f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) for (const [p, way] of along(l as LngLat[], 10)) { const k = key(p); near.set(k, [...(near.get(k) ?? []), [p[0], p[1], way]]); }
    }
    const r = this.map.getContainer().getBoundingClientRect(), seen = this.map.getBounds()!; let all = 0, known = 0;
    for (const road of roads) for (const [p, way] of along(road, 25)) {
      if (!seen.contains(p)) continue;
      const q = this.map.project(p); if (q.x < 0 || q.y < 0 || q.x > r.width || q.y > r.height) continue;
      all++; let hit = false;
      for (let x = -1; x < 2 && !hit; x++) for (let y = -1; y < 2 && !hit; y++) hit = (near.get(key(p, x, y)) ?? []).some(([a, b, w]) => Math.hypot((a - p[0]) * 97800, (b - p[1]) * 111320) <= 15 && Math.abs(((w - way + 630) % 180) - 90) < 30);
      if (hit) known++;
    }
    return { km: all * 0.025, knownKm: known * 0.025 };
  }
  setNight(n: boolean) { if (n === this.night) return; this.night = n; const go = () => this.map.setConfigProperty('basemap', 'lightPreset', n ? 'night' : 'day'); if (this.ready) go(); else this.map.once('style.load', go); }
  private ease(o: mapboxgl.CameraOptions) { this.pad(); this.map.flyTo({ ...o, duration: calm() ? 0 : 1600, essential: false }); }
  setView(v: '3d' | 'top') { if (v === this.view) return; this.view = v; this.ease(v === 'top' ? { pitch: 0, bearing: 0 } : { pitch: CAMERA.pitch, bearing: CAMERA.bearing }); }
  focus(p: LngLat, zoom = 15.6) { this.ease({ center: p, zoom, ...(this.view === 'top' ? {} : { pitch: 60 }) }); }
  fit(points: LngLat[]) { if (!points.length) return; const b = new mapboxgl.LngLatBounds(points[0], points[0]); for (const p of points) b.extend(p);
    this.map.setPadding({ left: 0, right: 0, top: 0, bottom: 0 }); // fitBounds adds its own padding to the one that is set
    this.map.fitBounds(b, { padding: covered(), maxZoom: 16, pitch: this.view === 'top' ? 0 : 40, bearing: this.map.getBearing(), duration: calm() ? 0 : 1200 }); }
  move(m: Move) { if (m === 'in') this.map.zoomIn(); else if (m === 'out') this.map.zoomOut(); else if (m === 'turn') this.ease({ bearing: this.map.getBearing() + 45 }); else this.ease(this.view === 'top' ? { ...CAMERA, pitch: 0, bearing: 0 } : CAMERA); }
  destroy() { this.watch.disconnect(); this.map.remove(); }
}
/** Small streets are coloured only close by; the page says so. */
const SMALL = ['street', 'service', 'street_limited', 'track', 'path', 'pedestrian', 'driveway'];
const ORDER = ['other', 'main', 'slow', 'mark', 'seg', 'closed'];
/** Points about every `step` metres along a line, each with the direction there in degrees. */
function* along(line: LngLat[], step: number): Generator<[LngLat, number]> { for (let i = 1; i < line.length; i++) { const [a, b] = [line[i - 1], line[i]], x = (b[0] - a[0]) * 97800, y = (b[1] - a[1]) * 111320, far = Math.hypot(x, y); if (!far) continue; const n = Math.max(1, Math.round(far / step)), way = (Math.atan2(x, y) * 180) / Math.PI + 360; for (let k = 0; k < n; k++) yield [[a[0] + ((b[0] - a[0]) * (k + 0.5)) / n, a[1] + ((b[1] - a[1]) * (k + 0.5)) / n], way]; } }
