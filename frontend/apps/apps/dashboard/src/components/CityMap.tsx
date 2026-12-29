import { errorText, type LngLat, type MapConfig } from '@raahi/shared';
import { createContext, forwardRef, useCallback, useContext, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react';
import { cityTiles, mapConfig, places, roads, server } from '../config';
import { EMPTY, HOME, MAP_NAME, shown, type Camera, type Coverage, type Layer, type Layers, type MapEngine, type MapKind, type Move, type Scene, type TrafficState } from '../model/engine';
import { renew } from '../fresh';
import { Icon } from './icons';
import { FlatCity } from '../model/flatCity';
import { AHEAD_COLOR, measured } from '../model/ahead';

export interface MapHandle { focus(p: LngLat, zoom?: number): void; fit(points: LngLat[]): void; move(m: Move): void; coverage(lines: LngLat[][]): Coverage | null; /** Back to what was shown last. */ recenter(): void; /** The cards over the map have changed: show the same subject in the free part, unless the person has moved the map. */ settle(): void; /** Rides behind one ambulance. null lets go. */ follow(id: string | null): void }
export interface MapState {
  setScene(s: Partial<Scene>): void; map: MapHandle;
  /** The map on the screen now, which is OpenStreetMap when the chosen one failed. */
  kind: MapKind; choose(k: MapKind): void; failed: string;
  /** Why a map cannot be chosen, or nothing. */
  /** The maps that this page can use. */
  kinds: MapKind[]; why: Partial<Record<MapKind, string>>; layers: Layers; setLayer(l: Layer, on: boolean): void; traffic: TrafficState; config: MapConfig | null; focused: boolean; setFocused(on: boolean): void;
}
export const LAYERS: Layers = { traffic: true, hospitals: true, ambulances: true, incidents: true, routes: true };
const still: MapHandle = { focus: () => {}, fit: () => {}, move: () => {}, coverage: () => null, recenter: () => {}, settle: () => {}, follow: () => {} };
/** One map for the whole app. Each page says what it wants to see on it with useScene. */
export const MapContext = createContext<MapState>({ setScene: () => {}, map: still, kind: 'osm', choose: () => {}, failed: '', kinds: [], why: {}, layers: LAYERS, setLayer: () => {}, traffic: { state: 'nothing', at: 0 }, config: null, focused: false, setFocused: () => {} });
export const useMap = () => useContext(MapContext);
/** Give a memoised object. Leaving the page clears the map. */
export function useScene(scene: Partial<Scene>) {
  const { setScene } = useMap();
  useEffect(() => setScene(scene), [scene, setScene]);
  useEffect(() => () => setScene({}), [setScene]);
}
/** What the server gives for the maps: keys made for browsers, only to people who are signed in. */
export function useMapConfig(): [MapConfig | null, boolean] {
  const [c, setC] = useState<MapConfig | null>(null), [done, setDone] = useState(false);
  useEffect(() => { let over = false; mapConfig().then(x => { if (!over) setC(x); }).catch(() => {}).finally(() => { if (!over) setDone(true); }); return () => { over = true; }; }, []);
  return [c, done];
}
/** Trying again does not help against these. */
const FINAL = /This browser|WebGL|limit|switched off|key|token/i;
export const SAVING = 'Switched off';
export const missing = (c: MapConfig | null, done: boolean): Partial<Record<MapKind, string>> => ({
  ...(c?.mapbox_token ? {} : { mapbox: c?.off.mapbox ? SAVING : done ? 'No Mapbox token is set on the server.' : 'Asking the server.' }), ...(c?.google_maps_key ? {} : { google: c?.off.google ? SAVING : done ? 'No browser key for Google Maps is set on the server.' : 'Asking the server.' }),
});

/** The 3D city colours the chosen way itself. The other maps get the measured parts as lines on top of it. */
const coloured = (kind: MapKind, s: Scene): Scene => {
  const main = kind === 'city' ? undefined : s.lines.find(l => l.tone === 'main' && l.traffic);
  return main ? { ...s, lines: [...s.lines, ...measured(main.line, main.traffic).map((p, n) => ({ id: `ahead${n}`, line: p.line, tone: 'seg' as const, color: AHEAD_COLOR[p.level] }))] } : s;
};
interface Props { kind: MapKind; scene: Partial<Scene>; layers: Layers; view: '3d' | 'top'; night: boolean; config: MapConfig | null; onFail(why: string): void; onTraffic(t: TrafficState): void }
/** Draws the chosen map, and only that one. The place and the zoom are kept when the map changes; nothing else goes from one provider to another. */
export const CityMap = forwardRef<MapHandle, Props>(function CityMap({ kind, scene, layers, view, night, config, onFail, onTraffic }, ref) {
  const [loose, setLoose] = useState(false), free = useRef(false), riding = useRef<string | null>(null), letGo = useCallback((on: boolean) => { free.current = on; setLoose(on); }, []);
  const box = useRef<HTMLDivElement>(null), engine = useRef<MapEngine | null>(null), camera = useRef<Camera>(HOME), wish = useRef<(() => void) | null>(null), early = useRef(false), [loading, setLoading] = useState(true), [note, setNote] = useState(''), [tries, setTries] = useState(0);
  useEffect(() => setTries(0), [kind]);
  const whole = useMemo<Scene>(() => shown(coloured(kind, { ...EMPTY, ...scene, follow: !!scene.follow && !loose, onTraffic: t => { onTraffic(t); scene.onTraffic?.(t); } }), layers), [kind, scene, layers, onTraffic, loose]);
  const latest = useRef({ whole, view, night }); latest.current = { whole, view, night };
  // Google's day and night colours are fixed when its map is made
  const again = kind === 'google' ? night : false;
  useEffect(() => {
    let gone = false, again2 = 0; const el = box.current!, start = camera.current; setLoading(true); setNote('');
    const fail = (e: unknown) => {
      if (gone) return;
      const text = e instanceof Error ? e.message : String(e);
      if (/dynamically imported module|Importing a module|module script/i.test(text) && renew()) return;
      // a short gap in the network: once more, and only then another map
      if (tries < 2 && !FINAL.test(text)) { again2 = window.setTimeout(() => { if (!gone) setTries(tries + 1); }, 1500 * (tries + 1)); return; }
      onFail(typeof e === 'string' ? e : e instanceof Error && /^(This browser|Google|Our own limit)/.test(e.message) ? e.message : `${MAP_NAME[kind]} could not load.`);
    };
    const ready = (e: MapEngine) => { if (gone) return e.destroy(); engine.current = e; const l = latest.current; e.setNight(l.night); e.setView(l.view); e.setScene(l.whole); requestAnimationFrame(() => requestAnimationFrame(() => { if (!gone) setLoading(false); })); if (early.current) { early.current = false; wish.current?.(); } };
    // these maps are counted by their provider: the server says yes or no first
    const allowed = (k: 'google' | 'mapbox' | 'cesium') => server.openMap(k).catch(e => { throw new Error(errorText(e)); });
    if (kind === 'mapbox') allowed('mapbox').then(() => import('../model/mapboxCity')).then(m => { if (!gone) ready(new m.MapboxCity(el, config?.mapbox_token ?? '', latest.current.night, fail, start)); }).catch(fail);
    else if (kind === 'google') allowed('google').then(() => import('../model/googleCity')).then(m => m.GoogleCity.open(el, config?.google_maps_key ?? '', config?.google_map_id ?? 'DEMO_MAP_ID', latest.current.night, fail, start)).then(ready).catch(fail);
    else if (kind === 'city') import('../model/cityScene').then(m => { if (!gone) ready(new m.CityScene(el, start, latest.current.night, latest.current.view, () => fail('This browser lost the 3D map.'))); }).catch(() => fail('This browser cannot draw the 3D city.'));
    else if (kind === 'cesium' && !document.createElement('canvas').getContext('webgl2')) fail(new Error('no WebGL'));
    else if (kind === 'cesium') Promise.all([import('../model/cesiumCity'), cityTiles().catch(() => ({ ready: false })), config?.cesium_token ? server.openMap('cesium').then(() => true, () => false) : false]).then(([m, have, ion]) => { if (!gone) ready(new m.CesiumCity(el, ion ? config!.cesium_token : null, roads(), t => { if (!gone) setNote(t); }, start, ion ? '' : 'our own data', have.ready)); }).catch(fail);
    else {
      // the detailed map needs the tiles on the server and WebGL in the browser; without one of them the plain road map takes its place, and says so
      const plain = (why: string) => { if (gone) return; const kept = roads(); kept.catch(() => { if (!gone) setNote('The roads could not be loaded from the server.'); }); ready(new FlatCity(el, kept, start, places())); if (why) setNote(why); };
      const swap = (why: string) => { if (gone) return; engine.current?.destroy(); engine.current = null; plain(why); };
      cityTiles().then(async have => {
        if (!have.ready) return plain('Simple map. Buildings and parks appear after "dev.ps1 map" on the server.');
        const m = await import('../model/vectorCity'); if (gone) return;
        try { ready(new m.VectorCity(el, server.base || location.origin, () => server.token, start, latest.current.night, latest.current.view, () => swap('Simple map: this browser cannot draw the detailed one.'))); } catch { plain('Simple map: this browser cannot draw the detailed one.'); }
      }).catch(() => plain(''));
    }
    return () => { gone = true; clearTimeout(again2); if (engine.current) { try { camera.current = engine.current.camera(); } catch { /* the map was lost: the last place stays */ } engine.current.destroy(); engine.current = null; } };
  }, [kind, again, config, onFail, tries]);
  useEffect(() => engine.current?.setScene(whole), [whole]);
  useEffect(() => engine.current?.setNight(night), [night]);
  useEffect(() => engine.current?.setView(view), [view]);
  const moved = useRef(false), timer = useRef(0);
  const settle = useCallback((always = false) => { if (always) moved.current = false; clearTimeout(timer.current); timer.current = window.setTimeout(() => { if (!moved.current && !(innerWidth < 900 && /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName ?? ''))) wish.current?.(); }, 340); }, []);
  // the window, the sheet or the phone's keyboard changed the size of the map: both ends of the route stay in sight
  useEffect(() => { const el = box.current!; let was = `${el.clientWidth}x${el.clientHeight}`; const see = new ResizeObserver(() => { const now = `${el.clientWidth}x${el.clientHeight}`; if (now !== was) { was = now; settle(true); } }), by = () => { moved.current = true; }; see.observe(el); el.addEventListener('pointerdown', by); el.addEventListener('wheel', by, { passive: true }); return () => { clearTimeout(timer.current); see.disconnect(); el.removeEventListener('pointerdown', by); el.removeEventListener('wheel', by); }; }, [settle]);
  // dragging or zooming with the wheel lets the map go. It never jumps back by itself: the button "Re-center" does that
  useEffect(() => {
    const el = box.current!; let from: [number, number] | null = null;
    const down = (e: PointerEvent) => { from = [e.clientX, e.clientY]; }, up = () => { from = null; }, wheel = () => letGo(true);
    const drag = (e: PointerEvent) => { if (from && e.buttons && Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 8) { from = null; letGo(true); } };
    el.addEventListener('pointerdown', down, true); el.addEventListener('pointermove', drag, true); el.addEventListener('pointerup', up, true); el.addEventListener('wheel', wheel, { passive: true });
    return () => { el.removeEventListener('pointerdown', down, true); el.removeEventListener('pointermove', drag, true); el.removeEventListener('pointerup', up, true); el.removeEventListener('wheel', wheel); };
  }, [letGo]);
  const back = () => { letGo(false); moved.current = false; if (scene.follow) return; if (wish.current) wish.current(); else engine.current?.move('home'); };
  const ask = (f: () => void) => { letGo(false); moved.current = false; wish.current = f; if (engine.current) f(); else early.current = true; };
  useImperativeHandle(ref, () => ({ focus: (p, z) => ask(() => engine.current?.focus(p, z)), fit: p => ask(() => engine.current?.fit(p)), move: m => { moved.current = true; engine.current?.move(m); }, coverage: l => engine.current?.coverage?.(l) ?? null, recenter: back, settle: () => settle(), follow: id => {
    const same = riding.current === id, go = () => { const e = engine.current; if (e?.follow) return e.follow(id); const at = latest.current.whole.trips.find(t => t.id === id)?.at; if (at) e?.focus(at, 16); };
    riding.current = id;
    if (same && id && free.current) wish.current = go; else ask(go);
  } }), [settle, scene.follow, letGo]);
  return <><div ref={box} className="stage" data-map={kind} role="region" aria-label={`Map of Gurugram, ${MAP_NAME[kind]}. What it shows is also written in the cards.`} />{(loading || note) && <p className="mapnote" role="status">{loading ? 'Loading the map' : note}</p>}
    {loose && !loading && <button className="recentre" onClick={back}><Icon name="aim" />Re-center</button>}</>;
});
