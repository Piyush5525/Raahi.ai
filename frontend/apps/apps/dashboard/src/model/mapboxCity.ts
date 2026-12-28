import { CITY_BOUNDARY, CITY_CENTER, lineLength, pointAt, type Incident, type LngLat } from '@raahi/shared';
import type { Feature } from 'geojson';
import mapboxgl from 'mapbox-gl';
import { iconPath } from '../components/icons';
import { calm, STATUS_COLOR, type CityEngine, type CityTrip, type Move } from './engine';

const HOME = { center: CITY_CENTER as [number, number], zoom: 12.1, pitch: 58, bearing: -28 };
/** Mapbox Standard: real 3D buildings, day and night light, scroll to zoom, drag to move, right-drag to turn. */
export class MapboxCity implements CityEngine {
  private map: mapboxgl.Map; private pins = new Map<string, mapboxgl.Marker>(); private data: Incident[] = []; private selected = ''; private ready = false; private view: '3d' | 'top' = '3d'; private night: boolean; private watch: ResizeObserver;
  constructor(el: HTMLElement, token: string, night: boolean, private onSelect: (id: string) => void, onFail: (why: string) => void) {
    if (!mapboxgl.supported()) throw new Error('WebGL is not available');
    this.night = night;
    const [w, s, e, n] = [76.86, 28.3, 77.25, 28.6];
    this.map = new mapboxgl.Map({ accessToken: token, container: el, style: 'mapbox://styles/mapbox/standard', config: { basemap: { lightPreset: night ? 'night' : 'day', theme: 'faded', showPointOfInterestLabels: false, showTransitLabels: false } }, ...HOME, minZoom: 10.5, maxBounds: [[w, s], [e, n]], antialias: true });
    this.map.on('error', ev => { const st = (ev.error as { status?: number }).status; if (!this.ready || st === 401 || st === 403) onFail(st === 401 || st === 403 ? 'Mapbox did not accept the token.' : 'Mapbox could not load.'); });
    this.map.on('style.load', () => {
      const geo = (coordinates: LngLat[]): Feature => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates } });
      this.map.addSource('city', { type: 'geojson', data: geo([...CITY_BOUNDARY, CITY_BOUNDARY[0]]) });
      this.map.addLayer({ id: 'city', type: 'line', source: 'city', slot: 'top', paint: { 'line-color': '#4f55e0', 'line-width': 2.5, 'line-dasharray': [2, 2], 'line-emissive-strength': 1 } });
      this.map.addSource('roads', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      this.map.addLayer({ id: 'roads', type: 'line', source: 'roads', slot: 'middle', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['get', 'color'], 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 4, 16, 12], 'line-emissive-strength': 1 } });
      this.map.addSource('trips', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      this.map.addLayer({ id: 'trips-edge', type: 'line', source: 'trips', slot: 'middle', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': ['case', ['get', 'on'], 12, 7], 'line-emissive-strength': 1 } });
      this.map.addLayer({ id: 'trips', type: 'line', source: 'trips', slot: 'middle', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['case', ['get', 'on'], '#0fa968', '#8e95bd'], 'line-width': ['case', ['get', 'on'], 8, 4], 'line-emissive-strength': 1 } });
      this.ready = true; this.draw(); this.drawTrips();
    });
    this.watch = new ResizeObserver(() => this.map.resize()); this.watch.observe(el);
    this.pad();
  }
  /** Keep the subject clear of the side cards. */
  private pad() { const wide = innerWidth >= 900; this.map.setPadding(wide ? { left: 300, right: 350, top: 70, bottom: 70 } : { left: 0, right: 0, top: 60, bottom: 0 }); }
  private draw() {
    if (!this.ready) return;
    (this.map.getSource('roads') as mapboxgl.GeoJSONSource).setData({ type: 'FeatureCollection', features: this.data.map(i => ({ type: 'Feature', properties: { color: STATUS_COLOR[i.status] }, geometry: { type: 'LineString', coordinates: i.path } })) });
    const keep = new Set(this.data.map(i => i.id));
    for (const [id, m] of this.pins) if (!keep.has(id)) { m.remove(); this.pins.delete(id); }
    for (const i of this.data) {
      let m = this.pins.get(i.id);
      if (!m) { const b = document.createElement('button'); b.addEventListener('click', e => { e.stopPropagation(); this.onSelect(i.id); this.focus(at(i)); }); m = new mapboxgl.Marker({ element: b, anchor: 'bottom' }).setLngLat(at(i)).addTo(this.map); this.pins.set(i.id, m); }
      const el = m.getElement();
      el.classList.add('pin'); for (const s of Object.keys(STATUS_COLOR)) el.classList.toggle(s, s === i.status);
      el.classList.toggle('on', i.id === this.selected); el.classList.toggle('needs', i.needsReview);
      el.setAttribute('aria-label', `${i.id}, ${i.junction}, ${i.status}`);
      el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="${iconPath(i.status)}"/></svg>`;
    }
  }
  setData(d: Incident[], s: string) { this.data = d; this.selected = s; this.draw(); }
  private trips: CityTrip[] = []; private cars = new Map<string, mapboxgl.Marker>(); private goal: mapboxgl.Marker | null = null; private pickTrip: (id: string) => void = () => {};
  setTrips(t: CityTrip[], onPick: (id: string) => void) { this.trips = t; this.pickTrip = onPick; this.drawTrips(); }
  private drawTrips() {
    if (!this.ready) return;
    (this.map.getSource('trips') as mapboxgl.GeoJSONSource).setData({ type: 'FeatureCollection', features: [...this.trips].sort((a, b) => Number(a.on) - Number(b.on)).map(t => ({ type: 'Feature', properties: { on: t.on }, geometry: { type: 'LineString', coordinates: t.line } })) });
    const live = new Set(this.trips.filter(t => t.at).map(t => t.id));
    for (const [id, m] of this.cars) if (!live.has(id)) { m.remove(); this.cars.delete(id); }
    for (const t of this.trips) {
      if (!t.at) continue;
      let m = this.cars.get(t.id);
      if (!m) { const b = document.createElement('button'); b.innerHTML = AMBULANCE; b.addEventListener('click', e => { e.stopPropagation(); this.pickTrip(t.id); }); m = new mapboxgl.Marker({ element: b }).setLngLat(t.at).addTo(this.map); this.cars.set(t.id, m); }
      m.setLngLat(t.at); const el = m.getElement(); el.classList.add('car'); el.classList.toggle('on', t.on); el.classList.toggle('urgent', t.urgent); el.setAttribute('aria-label', t.label);
    }
    const on = this.trips.find(t => t.on);
    this.goal?.remove(); this.goal = null;
    if (on) { const d = document.createElement('div'); d.className = 'goal'; d.innerHTML = GOAL; this.goal = new mapboxgl.Marker({ element: d, anchor: 'bottom' }).setLngLat(on.to).addTo(this.map); }
  }
  setNight(n: boolean) { if (n === this.night) return; this.night = n; const go = () => this.map.setConfigProperty('basemap', 'lightPreset', n ? 'night' : 'day'); if (this.ready) go(); else this.map.once('style.load', go); }
  private ease(o: mapboxgl.CameraOptions) { this.map.flyTo({ ...o, duration: calm() ? 0 : 1600, essential: false }); }
  setView(v: '3d' | 'top') { if (v === this.view) return; this.view = v; this.ease(v === 'top' ? { pitch: 0, bearing: 0 } : { pitch: HOME.pitch, bearing: HOME.bearing }); }
  focus(p: LngLat) { this.ease({ center: p, zoom: 15.4, ...(this.view === 'top' ? {} : { pitch: 64, bearing: this.map.getBearing() + 25 }) }); }
  move(m: Move) { if (m === 'in') this.map.zoomIn(); else if (m === 'out') this.map.zoomOut(); else if (m === 'turn') this.ease({ bearing: this.map.getBearing() + 45 }); else this.ease(this.view === 'top' ? { ...HOME, pitch: 0, bearing: 0 } : HOME); }
  destroy() { this.watch.disconnect(); this.map.remove(); }
}
const AMBULANCE = '<svg viewBox="-20 -20 40 40" aria-hidden="true"><path d="M-14-9H4V7h-18zM4-4h5l5 5v6H4z" fill="#fff"/><path d="M-5-6v9M-9.5-1.5h9" stroke="#d93636" stroke-width="2.800"/><circle cx="-7" cy="8" r="3.600" fill="#1d2147"/><circle cx="8" cy="8" r="3.600" fill="#1d2147"/></svg>';
const GOAL = '<svg width="38" height="48" viewBox="0 0 38 48" aria-hidden="true"><path d="M19 46C-4 28 0 2 19 2s23 26 0 44z" fill="#d93636" stroke="#fff" stroke-width="3"/><path d="M19 11v16M11 19h16" stroke="#fff" stroke-width="5"/></svg>';
const at = (i: Incident): LngLat => pointAt(i.path, lineLength(i.path) * 0.4);
