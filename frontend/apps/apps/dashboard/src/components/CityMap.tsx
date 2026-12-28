import type { LngLat } from '@raahi/shared';
import { createContext, forwardRef, useContext, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { MAPBOX_TOKEN, roads } from '../config';
import { EMPTY, type Coverage, type MapEngine, type Move, type Scene } from '../model/engine';
import { FlatCity } from '../model/flatCity';

export interface MapHandle { focus(p: LngLat, zoom?: number): void; fit(points: LngLat[]): void; move(m: Move): void; coverage(lines: LngLat[][]): Coverage | null }
/** One map for the whole app. Each page says what it wants to see on it with useScene. */
export const MapContext = createContext<{ setScene(s: Partial<Scene>): void; map: MapHandle; flat: boolean }>({ setScene: () => {}, flat: true, map: { focus: () => {}, fit: () => {}, move: () => {}, coverage: () => null } });
export const useMap = () => useContext(MapContext);
/** Give a memoised object. Leaving the page clears the map. */
export function useScene(scene: Partial<Scene>) {
  const { setScene } = useMap();
  useEffect(() => setScene(scene), [scene, setScene]);
  useEffect(() => () => setScene({}), [setScene]);
}

/** Mapbox when it can be used, else our own flat road map. `plain`: always the flat one. */
export const CityMap = forwardRef<MapHandle, { scene: Partial<Scene>; view: '3d' | 'top'; night: boolean; plain?: boolean; onFlat(flat: boolean): void }>(function CityMap({ scene, view, night, plain, onFlat }, ref) {
  const box = useRef<HTMLDivElement>(null), engine = useRef<MapEngine | null>(null), latest = useRef({ scene, view, night }), [failed, setFailed] = useState(''), [loading, setLoading] = useState(true), real = !!MAPBOX_TOKEN && !failed && !plain;
  latest.current = { scene, view, night };
  useEffect(() => {
    let gone = false; const el = box.current!; setLoading(true);
    const ready = (e: MapEngine) => { if (gone) return e.destroy(); engine.current = e; const l = latest.current; e.setNight(l.night); e.setScene({ ...EMPTY, ...l.scene }); e.setView(l.view); setLoading(false); };
    const fail = (why: string) => { if (!gone) setFailed(why); };
    onFlat(!real);
    if (real) import('../model/mapboxCity').then(m => { if (!gone) ready(new m.MapboxCity(el, MAPBOX_TOKEN, latest.current.night, fail)); }).catch((e: unknown) => fail(e instanceof Error && e.message.startsWith('This browser') ? e.message : 'The Mapbox map could not load.'));
    else ready(new FlatCity(el, roads()));
    return () => { gone = true; engine.current?.destroy(); engine.current = null; };
  }, [real, onFlat]);
  useEffect(() => engine.current?.setScene({ ...EMPTY, ...scene }), [scene]);
  useEffect(() => engine.current?.setNight(night), [night]);
  useEffect(() => engine.current?.setView(view), [view]);
  useImperativeHandle(ref, () => ({ focus: (p, z) => engine.current?.focus(p, z), fit: p => engine.current?.fit(p), move: m => engine.current?.move(m), coverage: l => engine.current?.coverage?.(l) ?? null }), []);
  return <><div ref={box} className="stage" data-map={real ? 'mapbox' : 'flat'} role="region" aria-label="Map of Gurugram. What it shows is also written in the cards." />{loading && <p className="mapnote" role="status">Loading the map</p>}{failed && !plain && <p className="mapnote" role="status">{failed} Showing the flat map. <button className="link" onClick={() => setFailed('')}>Try again</button></p>}</>;
});
