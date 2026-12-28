import type { LngLat } from '@raahi/shared';
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { MAPBOX_TOKEN } from '../config';
import type { CityEngine, CityTrip, Move } from '../model/engine';
import { ModelCity } from '../model/modelCity';

export interface MapHandle { focus(p: LngLat): void; move(m: Move): void }
/** The same map as the traffic dashboard, showing ambulances instead of incidents. */
export const HospitalMap = forwardRef<MapHandle, { trips: CityTrip[]; view: '3d' | 'top'; night: boolean; onPick(id: string): void }>(function HospitalMap({ trips, view, night, onPick }, ref) {
  const box = useRef<HTMLDivElement>(null), engine = useRef<CityEngine | null>(null), pick = useRef(onPick), latest = useRef({ trips, view, night }), [failed, setFailed] = useState(''), [loading, setLoading] = useState(!!MAPBOX_TOKEN), real = !!MAPBOX_TOKEN && !failed;
  pick.current = onPick; latest.current = { trips, view, night };
  useEffect(() => {
    let gone = false; const el = box.current!, none = () => {};
    const ready = (e: CityEngine) => { if (gone) return e.destroy(); engine.current = e; const l = latest.current; e.setNight(l.night); e.setTrips?.(l.trips, id => pick.current(id)); e.setView(l.view); };
    if (real) import('../model/mapboxCity').then(m => { if (!gone) ready(new m.MapboxCity(el, MAPBOX_TOKEN, latest.current.night, none, setFailed)); }).catch(() => setFailed('Mapbox could not load.'));
    else ready(new ModelCity(el, none));
    const t = setTimeout(() => setLoading(false), 2500);
    return () => { gone = true; clearTimeout(t); engine.current?.destroy(); engine.current = null; };
  }, [real]);
  useEffect(() => engine.current?.setTrips?.(trips, id => pick.current(id)), [trips]);
  useEffect(() => engine.current?.setNight(night), [night]);
  useEffect(() => engine.current?.setView(view), [view]);
  useImperativeHandle(ref, () => ({ focus: p => engine.current?.focus(p), move: m => engine.current?.move(m) }), []);
  return <><div ref={box} className="stage" role="img" aria-label="Map of incoming ambulances. They are also listed under Incoming." />{real && loading && <p className="mapnote" role="status">Loading the map</p>}{failed && <p className="mapnote" role="status">{failed} Showing the built-in 3D model.</p>}</>;
});
