import type { LngLat } from '@raahi/shared';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Card, Cols, Column, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';

const KIND = { accident: 'Accident', blockage: 'Road blocked', breakdown: 'Broken-down vehicle', congestion: 'Heavy traffic', other: 'Something else' };
const PASS = { open: 'Traffic is moving', partial: 'Some lanes blocked', closed: 'Nothing getting past', unsure: 'Not sure' };
const WAY = { N: 'North', NE: 'North-east', E: 'East', SE: 'South-east', S: 'South', SW: 'South-west', W: 'West', NW: 'North-west', unknown: 'Not sure' };
const STEPS = ['Place', 'Type', 'Access', 'Send'], ASK = ['Where is it?', 'What happened?', 'Can vehicles pass?', 'Check and send'];
/** A road problem in four short steps: place, type, access, send. It stays unverified until an operator decides, and closes no road by itself. */
export function ReportPage({ role }: { role: string }) {
  const toast = useToast(), { map } = useMap(), [step, setStep] = useState(0), [at, setAt] = useState<LngLat | null>(null), [kind, setKind] = useState(''), [pass, setPass] = useState(''), [way, setWay] = useState('unknown'), [roads, setRoads] = useState<string[] | null>(null), [road, setRoad] = useState(''), [note, setNote] = useState(''), [still, setStill] = useState(role !== 'driver'), { busy, error, setError, run } = useRun();
  const id = useRef(crypto.randomUUID()), head = useRef<HTMLHeadingElement>(null), first = useRef(true);
  const put = useMemo(() => (p: LngLat) => { setAt(p); setError(''); }, [setError]);
  // a tap moves the place only while the place is being chosen, so that moving the map later changes nothing
  useScene(useMemo(() => (step === 0 ? { pin: at, onPlace: put } : { pin: at }), [at, step, put]));
  useEffect(() => { setRoad(''); setRoads(null); if (!at) return; let over = false; server.roadsAt(at[1], at[0], way).then(r => { if (!over) { setRoads(r); if (r.length === 1) setRoad(r[0]); } }).catch(() => {}); return () => { over = true; }; }, [at, way]);
  useEffect(() => { if (first.current) { first.current = false; return; } head.current?.focus(); }, [step]);
  const here = () => (!('geolocation' in navigator) || !isSecureContext) ? setError('This browser gives no position here. Tap the place on the map.') : navigator.geolocation.getCurrentPosition(p => { const l: LngLat = [p.coords.longitude, p.coords.latitude]; put(l); map.focus(l, 16); }, () => setError('Your position is not available. Tap the place on the map.'), { enableHighAccuracy: true, timeout: 10000 });
  const go = (n: number) => { setError(''); setStep(n); };
  const next = () => { const bad = [!at && 'Tap the place on the map first.', !kind && 'Choose what happened.', !pass && 'Choose if vehicles can pass.'][step]; if (bad) return setError(bad); go(step + 1); };
  const send = () => {
    if (!still) return setError('Stop the ambulance first, or let your partner do this.');
    void run(async () => { const r = await server.report({ lat: at![1], lon: at![0], type: kind, passability: pass, direction: way, ...(road ? { road } : {}), ...(note.trim() ? { note: note.trim() } : {}), report_id: id.current, stopped_or_passenger: still }); id.current = crypto.randomUUID(); toast(r.status === 'duplicate' ? 'This was already sent' : 'Report sent. An operator will check it.'); setAt(null); setKind(''); setPass(''); setWay('unknown'); setNote(''); setStill(role !== 'driver'); setStep(0); });
  };
  const pick = (legend: string, all: Record<string, string>, on: string, set: (v: string) => void) => <fieldset><legend className="vh">{legend}</legend><div className="pick tall">{Object.entries(all).map(([k, t]) => <button key={k} type="button" aria-pressed={on === k} onClick={() => { set(k); setError(''); }}>{t}</button>)}</div></fieldset>;
  const place = roads === null ? 'Place chosen' : roads.length === 1 ? roads[0] : roads.length ? road || 'One of several roads' : 'No named road here';
  return <Cols title={`Step ${step + 1} of 4`}><Column side="right"><Card name="Report incident" icon="road" fixed>
    <ol className="steps four">{STEPS.map((s, i) => <li key={s} className={i <= step ? 'on' : ''} aria-current={i === step ? 'step' : undefined}>{i < step ? <button className="link" onClick={() => go(i)}>{s}</button> : s}</li>)}</ol>
    <h3 className="ask" tabIndex={-1} ref={head}>{ASK[step]}</h3>
    {step === 0 && <><p>{at ? <><b>{place}</b><br /><span className="soft small">Tap the map again to move it.</span></> : 'Tap the place on the map.'}</p><button className="plain" onClick={here}>Use my position</button>
      {roads && roads.length > 1 && <label>Which road?<select value={road} onChange={e => setRoad(e.target.value)}><option value="">Not sure</option>{roads.map(r => <option key={r}>{r}</option>)}</select></label>}</>}
    {step === 1 && pick('What happened?', KIND, kind, setKind)}
    {step === 2 && <>{pick('Can vehicles pass?', PASS, pass, setPass)}<label>Direction of the blocked traffic<select value={way} onChange={e => setWay(e.target.value)}>{Object.entries(WAY).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label></>}
    {step === 3 && <><dl className="facts"><dt>Place</dt><dd>{place}</dd><dt>Type</dt><dd>{KIND[kind as keyof typeof KIND]}</dd><dt>Access</dt><dd>{PASS[pass as keyof typeof PASS]}</dd><dt>Direction</dt><dd>{WAY[way as keyof typeof WAY]}</dd></dl>
      <label>Note. Optional<input maxLength={280} value={note} onChange={e => setNote(e.target.value)} /></label>
      {role === 'driver' && <label className="tick"><input type="checkbox" checked={still} onChange={e => { setStill(e.target.checked); setError(''); }} />We are stopped, or I am not the one driving</label>}
      <p className="soft small">Your report is unverified until an operator checks it. It never closes a road by itself.</p></>}
    {error && <p className="err" role="alert">{error}</p>}
    <div className={step ? 'two' : ''}>{step > 0 && <button className="plain" onClick={() => go(step - 1)}>Back</button>}<button className="main full" disabled={busy} onClick={step < 3 ? next : send}>{step < 3 ? 'Next' : busy ? 'Sending' : 'Send the report'}</button></div></Card></Column><Zoom /></Cols>;
}
