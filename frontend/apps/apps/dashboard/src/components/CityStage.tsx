import { junction, lineLength, pointAt, type Incident } from '@raahi/shared';
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type { CityEngine, Move } from '../model/engine';
import { ModelCity } from '../model/modelCity';

export interface StageHandle { focusIncident(i: Incident): void; focusJunction(id: string): void; move(m: Move): void }
interface Props { token: string; incidents: Incident[]; selected: string; view: '3d' | 'top'; night: boolean; onSelect(id: string): void; hidden?: boolean; still?: boolean }

/** Shows Mapbox when there is a token. Without one, or if Mapbox cannot load, it shows the built-in 3D model instead. */
export const CityStage = forwardRef<StageHandle, Props>(function CityStage({ token, incidents, selected, view, night, onSelect, hidden, still }, ref) {
  const box = useRef<HTMLDivElement>(null), engine = useRef<CityEngine | null>(null), pick = useRef(onSelect), latest = useRef({ incidents, selected, night, view });
  const [failed, setFailed] = useState(''), useMapbox = !!token && !failed && !still;
  pick.current = onSelect; latest.current = { incidents, selected, night, view };
  useEffect(() => {
    const el = box.current!; let gone = false;
    const ready = (e: CityEngine) => { if (gone) return e.destroy(); engine.current = e; const l = latest.current; e.setNight(l.night); e.setData(l.incidents, l.selected); e.setView(l.view); };
    if (useMapbox) import('../model/mapboxCity').then(m => { if (!gone) ready(new m.MapboxCity(el, token, latest.current.night, id => pick.current(id), setFailed)); }).catch(() => setFailed('Mapbox could not load.'));
    else ready(new ModelCity(el, id => pick.current(id), !!still));
    return () => { gone = true; engine.current?.destroy(); engine.current = null; };
  }, [useMapbox, token, still]);
  useEffect(() => engine.current?.setData(incidents, selected), [incidents, selected]);
  useEffect(() => engine.current?.setNight(night), [night]);
  useEffect(() => engine.current?.setView(view), [view]);
  useImperativeHandle(ref, () => ({
    focusIncident: i => engine.current?.focus(pointAt(i.path, lineLength(i.path) * 0.4)),
    focusJunction: id => engine.current?.focus(junction(id).position), move: m => engine.current?.move(m),
  }), []);
  return <><div ref={box} className="stage" aria-hidden={hidden} role="img" aria-label="3D map of Gurugram. Incidents are also listed in the review queue." />{failed && !still && <p className="mapnote" role="status">{failed} Showing the built-in 3D model.</p>}{!token && !still && <p className="mapnote">Add your Mapbox token to see the real map.</p>}</>;
});
