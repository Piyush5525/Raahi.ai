/// <reference types="google.maps" />
import type { LngLat } from '@raahi/shared';
import { iconPath } from '../components/icons';
import { calm, covered, EMPTY, FEATURE_NAME, goalOf, HOME, LINE_COLOR, STATUS_COLOR, type Camera, type MapEngine, type Move, type Scene } from './engine';
import { AMBULANCE, at, GOAL } from './marks';

type Libs = [google.maps.MapsLibrary, google.maps.MarkerLibrary];
let libs: Promise<Libs> | null = null, refused = false; const heard = new Set<() => void>();
/** Google's own script, once for the page and only when somebody chooses this map. */
function load(key: string): Promise<Libs> {
  return (libs ??= new Promise<Libs>((done, fail) => {
    const w = window as unknown as Record<string, unknown>;
    w.gm_authFailure = () => { refused = true; for (const f of heard) f(); };
    w.raahiGoogle = () => void Promise.all([google.maps.importLibrary('maps'), google.maps.importLibrary('marker')]).then(l => done(l as unknown as Libs), fail);
    const s = document.createElement('script');
    s.src = `https://maps.googleapis.com/maps/api/js?${new URLSearchParams({ key, v: 'weekly', language: 'en', region: 'IN', loading: 'async', callback: 'raahiGoogle' })}`;
    s.onerror = () => { s.remove(); libs = null; fail(new Error('Google Maps could not be reached.')); };
    document.head.append(s);
  }));
}
const point = ([lng, lat]: LngLat) => ({ lat, lng });
type Pin = google.maps.marker.AdvancedMarkerElement;

/** Google's map with Google's own traffic layer. Nothing of Google's is read out of it, stored, or shown on another map. */
export class GoogleCity implements MapEngine {
  private pins = new Map<string, Pin>(); private drawn: google.maps.Polyline[] = []; private jam: google.maps.TrafficLayer | null = null; private s: Scene = EMPTY; private view: '3d' | 'top' = '3d'; private followed = 0; private areas: google.maps.Data; private over = () => {};

  static async open(el: HTMLElement, key: string, mapId: string, night: boolean, onFail: (why: string) => void, start: Camera): Promise<GoogleCity> {
    const no = 'Google did not accept the map key for this address.';
    if (refused) throw new Error(no);
    const [maps, marker] = await load(key), box = document.createElement('div'); box.className = 'stage'; el.append(box);
    const map = new maps.Map(box, { center: point(start.center), zoom: start.zoom, mapId, colorScheme: (night ? 'DARK' : 'LIGHT') as google.maps.ColorScheme, renderingType: 'VECTOR' as google.maps.RenderingType, disableDefaultUI: true, keyboardShortcuts: true, gestureHandling: 'greedy', clickableIcons: false, minZoom: 10, tiltInteractionEnabled: true, headingInteractionEnabled: true });
    return new GoogleCity(map, box, maps, marker, () => onFail(no));
  }
  private constructor(private map: google.maps.Map, private box: HTMLElement, private maps: google.maps.MapsLibrary, private marker: google.maps.MarkerLibrary, fail: () => void) {
    heard.add(fail); this.over = () => heard.delete(fail);
    this.areas = new maps.Data({ map }); this.areas.setStyle(f => ({ clickable: false, visible: (map.getZoom() ?? 0) >= 13, fillColor: '#4f55e0', fillOpacity: 0.12, strokeColor: '#4f55e0', strokeWeight: f.getGeometry()?.getType() === 'LineString' ? 3 : 2 }));
    map.addListener('click', (e: google.maps.MapMouseEvent) => { if (e.latLng) this.s.onPlace([e.latLng.lng(), e.latLng.lat()]); });
    let near = false; map.addListener('zoom_changed', () => { const z = map.getZoom() ?? 0, n = z >= 13; if (n !== near) { near = n; this.areas.setStyle(this.areas.getStyle()); } box.classList.toggle('far', z < 11.5); box.classList.toggle('gates', z >= 15.5); });
    map.addListener('idle', () => { this.untangle(); if (this.s.traffic) this.s.onTraffic({ state: 'shown', at: 0 }); });
  }
  private put(id: string, p: LngLat, cls: string, html: string, label: string, onClick?: () => void, bottom = false, z = 1) {
    let m = this.pins.get(id);
    if (!m) { const d = document.createElement('div'); m = new this.marker.AdvancedMarkerElement({ map: this.map, position: point(p), content: d, gmpClickable: !!onClick }); if (onClick) m.addEventListener('gmp-click', onClick); this.pins.set(id, m); }
    const d = m.querySelector<HTMLElement>('.gm') ?? m.content as HTMLElement;
    d.className = `gm ${cls}${bottom ? ' up' : ''}`; if (d.dataset.html !== html) { d.innerHTML = html; d.dataset.html = html; }
    m.position = point(p); m.title = label; m.zIndex = z;
  }
  setScene(s: Scene) {
    const old = this.s, first = old === EMPTY; this.s = s; const keep = new Set<string>();
    const pin = (id: string, ...a: Parameters<GoogleCity['put']> extends [string, ...infer R] ? R : never) => { keep.add(id); this.put(id, ...a); };
    for (const h of s.hospitals) { const mark = document.createElement('span'); mark.textContent = h.name; pin(`h:${h.id}`, h.at, `spot ${h.tone}`, `<b>${h.tone === 'from' ? 'A' : h.tone === 'to' ? 'B' : 'H'}</b>${mark.outerHTML}`, h.name, () => this.s.onPick('hospital', h.id), false, h.tone === 'plain' ? 2 : 4); }
    for (const i of s.incidents) pin(`i:${i.id}`, at(i), `pin ${i.status}${i.id === s.selected ? ' on' : ''}${i.needsReview ? ' needs' : ''}`, `<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="${iconPath(i.status)}"/></svg>`, `${i.road}, ${i.status}`, () => this.s.onPick('incident', i.id), true, 5);
    for (const t of s.trips) if (t.at) pin(`t:${t.id}`, t.at, `car${t.on ? ' on' : ''}${t.urgent ? ' urgent' : ''}`, AMBULANCE, t.label, () => this.s.onPick('trip', t.id), false, 6);
    if (s.car) pin('car', s.car.at, `car on${s.car.lost ? ' lost' : ''}`, AMBULANCE, 'Ambulance', undefined, false, 7);
    const goal = goalOf(s); if (goal) pin('goal', goal, 'goal', GOAL, 'Destination', undefined, true, 3);
    if (s.pin) pin('pin', s.pin, 'goal', GOAL, 'Chosen place', undefined, true, 8);
    for (const f of (s.features?.features ?? [])) if (f.geometry.type === 'Point') { const foot = !!f.properties.on_foot_only; pin(`g:${String(f.properties.id)}`, f.geometry.coordinates as LngLat, `gate${foot ? ' foot' : ''}`, '', `${FEATURE_NAME[String(f.properties.kind)] ?? 'Gate'}, not verified`, undefined, false, 1); }
    for (const [id, m] of this.pins) if (!keep.has(id)) { m.map = null; this.pins.delete(id); }
    if (first || s.features !== old.features) { this.areas.forEach(f => this.areas.remove(f)); if (s.features) this.areas.addGeoJson({ type: 'FeatureCollection', features: s.features.features.filter(f => f.geometry.type !== 'Point') }); }
    if (first || s.lines !== old.lines || s.trips !== old.trips || s.incidents !== old.incidents) this.lines();
    if (first ? s.traffic : s.traffic !== old.traffic || s.onTraffic !== old.onTraffic) { this.jam ??= new this.maps.TrafficLayer({ autoRefresh: true }); this.jam.setMap(s.traffic ? this.map : null); if (s.traffic) s.onTraffic({ state: 'shown', at: 0 }); }
    if (s.follow && s.car && !s.car.lost && Date.now() - this.followed > 900) { this.followed = Date.now(); this.focus(s.car.at, Math.max(this.map.getZoom() ?? 0, 15)); }
    setTimeout(() => this.untangle(), 120);
  }
  private lines() {
    for (const l of this.drawn) l.setMap(null); this.drawn = [];
    const add = (line: LngLat[], colour: string, weight: number, z: number) => { if (line.length > 1) this.drawn.push(new this.maps.Polyline({ map: this.map, path: line.map(point), strokeColor: colour, strokeWeight: weight, strokeOpacity: 1, zIndex: z, clickable: false })); };
    for (const t of this.s.trips) { add(t.line, '#ffffff', t.on ? 11 : 6, 1); add(t.line, t.on ? '#0fa968' : '#8e95bd', t.on ? 7 : 4, 2); }
    const order = ['other', 'main', 'slow', 'mark', 'seg', 'closed'];
    for (const l of this.s.lines) { const z = 3 + 2 * order.indexOf(l.tone); if (l.tone !== 'seg') add(l.line, '#ffffff', l.tone === 'other' ? 7 : 13, z); add(l.line, l.color ?? LINE_COLOR[l.tone], l.tone === 'other' ? 4 : l.tone === 'seg' ? 5 : 9, z + 1); }
    for (const i of this.s.incidents) add(i.path, STATUS_COLOR[i.status], 6, 20);
  }
  /** Names that would lie over another name or mark are tried on the other sides, then left out. The mark itself always stays. */
  private untangle() {
    const all = [...this.box.querySelectorAll<HTMLElement>('.gm')], taken = all.map(e => (e.querySelector('b') ?? e).getBoundingClientRect()), hits = (r: DOMRect, own: DOMRect) => taken.some(t => t !== own && r.left < t.right && r.right > t.left && r.top < t.bottom && r.bottom > t.top);
    for (const e of [...this.box.querySelectorAll<HTMLElement>('.gm.spot')].sort((a, b) => Number(a.classList.contains('plain')) - Number(b.classList.contains('plain')))) {
      const name = e.querySelector('span')!, own = taken[all.indexOf(e)]; let ok = false;
      for (const side of ['', 'above', 'right', 'left']) { name.className = side; const r = name.getBoundingClientRect(); if (!hits(r, own)) { taken.push(r); ok = true; break; } }
      if (!ok) name.className = 'gone';
    }
  }
  setNight() { /* the colours of Google's map are fixed when it is made: CityMap makes a new one */ }
  setView(v: '3d' | 'top') { this.view = v; this.map.setTilt(v === 'top' ? 0 : 45); if (v === 'top') this.map.setHeading(0); }
  focus(p: LngLat, zoom = 15.6) { const c = covered(); this.map.setZoom(Math.round(zoom)); this.map.setCenter(point(p)); this.map.panBy((c.right - c.left) / 2, (c.bottom - c.top) / 2); }
  fit(points: LngLat[]) { if (!points.length) return; if (points.length < 2) return this.focus(points[0]); let w = 180, e = -180, s = 90, n = -90; for (const [x, y] of points) { w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y); } this.map.setTilt(0); this.map.fitBounds({ west: w, east: e, south: s, north: n }, covered()); if (this.view === '3d' && !calm()) google.maps.event.addListenerOnce(this.map, 'idle', () => { if (this.view === '3d') this.map.setTilt(35); }); }
  move(m: Move) { if (m === 'in') this.map.setZoom((this.map.getZoom() ?? 12) + 1); else if (m === 'out') this.map.setZoom((this.map.getZoom() ?? 12) - 1); else if (m === 'turn') this.map.setHeading((this.map.getHeading() ?? 0) + 45); else { this.map.setHeading(0); this.look(HOME); } }
  camera() { const c = this.map.getCenter(); return { center: (c ? [c.lng(), c.lat()] : HOME.center) as LngLat, zoom: this.map.getZoom() ?? HOME.zoom }; }
  look(c: Camera) { this.map.setCenter(point(c.center)); this.map.setZoom(c.zoom); }
  destroy() { this.over(); for (const m of this.pins.values()) m.map = null; this.jam?.setMap(null); google.maps.event.clearInstanceListeners(this.map); this.box.remove(); }
}
