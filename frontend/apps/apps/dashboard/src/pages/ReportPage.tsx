import type { LngLat } from '@raahi/shared';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Card, Cols, Column, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';

const KIND = { accident: 'Accident', blockage: 'Road blocked', breakdown: 'Broken-down vehicle', congestion: 'Heavy traffic', other: 'Something else' };
const PASS = { open: 'Traffic is moving', partial: 'Some lanes blocked', closed: 'Nothing getting past', unsure: 'Not sure' };
const WAY = { N: 'North', NE: 'North-east', E: 'East', SE: 'South-east', S: 'South', SW: 'South-west', W: 'West', NW: 'North-west', unknown: 'Not sure' };
/** A road problem, placed on the map. It stays unconfirmed until an operator decides. */
export function ReportPage({ role }: { role: string }) {
  const toast = useToast(), { map } = useMap(), [at, setAt] = useState<LngLat | null>(null), [kind, setKind] = useState(''), [pass, setPass] = useState(''), [way, setWay] = useState('unknown'), [roads, setRoads] = useState<string[]>([]), [road, setRoad] = useState(''), [note, setNote] = useState(''), [still, setStill] = useState(role !== 'driver'), { busy, error, setError, run } = useRun();
  const id = useRef(crypto.randomUUID());
  useScene(useMemo(() => ({ pin: at, onPlace: setAt }), [at]));
  useEffect(() => { setRoad(''); setRoads([]); if (!at) return; let over = false; server.roadsAt(at[1], at[0], way).then(r => { if (!over) { setRoads(r); if (r.length === 1) setRoad(r[0]); } }).catch(() => {}); return () => { over = true; }; }, [at, way]);
  const here = () => (!('geolocation' in navigator) || !isSecureContext) ? setError('This browser gives no position here. Click the place on the map.') : navigator.geolocation.getCurrentPosition(p => { const l: LngLat = [p.coords.longitude, p.coords.latitude]; setAt(l); map.focus(l, 16); }, () => setError('Your position is not available. Click the place on the map.'), { enableHighAccuracy: true, timeout: 10000 });
  const send = () => {
    const bad = !at ? 'Click the place on the map first.' : !kind ? 'Choose what happened.' : !pass ? 'Choose if vehicles can pass.' : !still ? 'Stop the ambulance first, or let your partner do this.' : '';
    if (bad) return setError(bad);
    void run(async () => { const r = await server.report({ lat: at![1], lon: at![0], type: kind, passability: pass, direction: way, ...(road ? { road_id: road } : {}), ...(note.trim() ? { note: note.trim() } : {}), report_id: id.current, stopped_or_passenger: still }); id.current = crypto.randomUUID(); toast(r.status === 'duplicate' ? 'This was already sent' : 'Report sent. An operator will check it.'); setAt(null); setKind(''); setPass(''); setNote(''); });
  };
  const pick = (all: Record<string, string>, on: string, set: (v: string) => void) => <div className="pick">{Object.entries(all).map(([k, t]) => <button key={k} type="button" aria-pressed={on === k} onClick={() => { set(k); setError(''); }}>{t}</button>)}</div>;
  return <Cols title="Report incident"><Column side="right"><Card name="Report incident" sub={at ? 'Place chosen' : 'Click the place on the map'} icon="road" fixed>
    <button className="plain" onClick={here}>Use my position</button>
    <fieldset><legend>What happened?</legend>{pick(KIND, kind, setKind)}</fieldset><fieldset><legend>Can vehicles pass?</legend>{pick(PASS, pass, setPass)}</fieldset>
    <label>Direction of the blocked traffic<select value={way} onChange={e => setWay(e.target.value)}>{Object.entries(WAY).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
    {roads.length > 1 && <label>Which road?<select value={road} onChange={e => setRoad(e.target.value)}><option value="">Not sure</option>{roads.map(r => <option key={r}>{r}</option>)}</select></label>}{roads.length === 1 && <p className="soft">On {roads[0]}</p>}
    <label>Note. Optional<input maxLength={280} value={note} onChange={e => setNote(e.target.value)} /></label>
    {role === 'driver' && <label className="tick"><input type="checkbox" checked={still} onChange={e => setStill(e.target.checked)} />We are stopped, or I am not the one driving</label>}
    {error && <p className="err" role="alert">{error}</p>}<button className="main" disabled={busy} onClick={send}>{busy ? 'Sending' : 'Send the report'}</button>
    <p className="soft small">A report alone never closes a road. An operator checks it first.</p></Card></Column><Zoom /></Cols>;
}
