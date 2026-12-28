import type { Access, Boundary, Geo, HospitalPlace, LngLat } from '@raahi/shared';
import { useEffect, useState } from 'react';
import { useRun, useToast } from '../components/ui';
import { server } from '../config';
import { FEATURE_NAME } from '../model/engine';

const KIND: Record<string, string> = { entry_gate: 'Entry gate', exit_gate: 'Exit gate', emergency_dropoff: 'Emergency drop-off', approach_road: 'Approach road' };
const HOW = ['Visited in person', 'Told by the hospital by telephone', 'Written answer of the hospital'], EDGE = ['possible_enclosure', 'hospital_site'];
const today = () => new Date().toLocaleDateString('sv-SE');
/** What an operator found out about the entrances and the edge of the grounds. Saving it never switches ambulance routing on. */
export function EntranceCheck({ place, features, spot, onSaved }: { place: HospitalPlace; features: Geo | null; spot: LngLat | null; onSaved(): void }) {
  const [open, setOpen] = useState(false), [kind, setKind] = useState('entry_gate'), old = place.access[kind] as Access | null, [status, setStatus] = useState<Access['status']>('verified'), [lat, setLat] = useState(''), [lon, setLon] = useState(''), [how, setHow] = useState(''), [on, setOn] = useState(today), [limits, setLimits] = useState(''), [er, setEr] = useState(''), [notes, setNotes] = useState(''), toast = useToast(), { busy, error, setError, run } = useRun(), [said, setSaid] = useState<string[]>([]);
  const [edges, setEdges] = useState<Boundary[]>([]), outline = features?.features.find(f => f.properties.hospital_id === place.hospital_id && EDGE.includes(String(f.properties.kind)) && f.geometry.type === 'Polygon'), edge = edges.find(b => b.hospital_id === place.hospital_id);
  const load = () => void server.boundaries().then(setEdges).catch(() => {}); useEffect(() => { if (open) load(); }, [open]);
  useEffect(() => { if (spot) { setLat(spot[1].toFixed(6)); setLon(spot[0].toFixed(6)); } }, [spot]);
  useEffect(() => { setLat(old?.lat?.toFixed(6) ?? ''); setLon(old?.lon?.toFixed(6) ?? ''); setLimits(old?.restrictions ?? ''); setNotes(old?.notes ?? ''); setSaid([]); }, [kind]);
  const save = () => {
    if (status !== 'unverified' && (!how.trim() || !on)) return setError('Say how it was checked, and on which day.');
    if (status === 'verified' && !(lat && lon)) return setError('Click the exact place on the map, or type its coordinates.');
    void run(async () => { const r = await server.checkAccess(place.hospital_id, kind, { status, ...(lat && lon ? { lat: Number(lat), lon: Number(lon) } : {}), ...(status === 'unverified' ? {} : { source: how.trim(), verified_on: on }), ...(notes.trim() ? { notes: notes.trim() } : {}), ...(limits.trim() ? { restrictions: limits.trim() } : {}), ...(er ? { emergency_access: er === 'yes' } : {}), version: old?.version ?? 0 }); setSaid(r.warnings); toast('Saved. Ambulance routing stays off.'); onSaved(); });
  };
  const judge = (s: 'verified' | 'rejected') => { if (!how.trim() || !on) return setError('Say how it was checked, and on which day.'); void run(async () => { await server.checkBoundary(place.hospital_id, { status: s, from_feature: Number(outline!.properties.id), source: how.trim(), verified_on: on, ...(notes.trim() ? { notes: notes.trim() } : {}), version: edge?.version ?? 0 }); toast('The boundary was saved'); load(); }); };
  if (!open) return <button className="plain" onClick={() => setOpen(true)}>Record a check of the entrances</button>;
  return <fieldset className="entrance"><legend>What was checked</legend><p className="soft small">Only write down what a person has really checked. Your name and the time are kept with it. This does not switch ambulance routing on.</p>
    <label>Which part<select value={kind} onChange={e => setKind(e.target.value)}>{Object.entries(KIND).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
    <div className="pick">{([['verified', 'Usable'], ['rejected', 'Not usable'], ['unverified', 'Not known']] as const).map(([v, t]) => <button key={v} type="button" aria-pressed={status === v} onClick={() => setStatus(v)}>{t}</button>)}</div>
    <div className="two"><label>Latitude<input inputMode="decimal" value={lat} onChange={e => setLat(e.target.value)} /></label><label>Longitude<input inputMode="decimal" value={lon} onChange={e => setLon(e.target.value)} /></label></div><p className="soft small">Or click the place on the map.</p>
    <label>How it was checked<input list="how" maxLength={300} value={how} onChange={e => setHow(e.target.value)} /><datalist id="how">{HOW.map(h => <option key={h}>{h}</option>)}</datalist></label><label>On which day<input type="date" max={today()} value={on} onChange={e => setOn(e.target.value)} /></label>
    <label>Limits for vehicles. Optional<input maxLength={300} placeholder="Height, one way, closed at night" value={limits} onChange={e => setLimits(e.target.value)} /></label>
    <label>Does it lead to the emergency department?<select value={er} onChange={e => setEr(e.target.value)}><option value="">Not known</option><option value="yes">Yes</option><option value="no">No</option></select></label>
    <label>Notes. Optional<input maxLength={300} value={notes} onChange={e => setNotes(e.target.value)} /></label>
    {error && <p className="err" role="alert">{error}</p>}{said.map(w => <p key={w} className="note">{w}</p>)}<button className="main" disabled={busy} onClick={save}>Save the check</button>
    <h3>Edge of the grounds</h3><p className="small">{edge ? `${edge.status === 'verified' ? 'Confirmed' : 'Rejected'} on ${edge.verified_on}. ${edge.verification_source}` : outline ? `Not confirmed. The map shows it as “${(FEATURE_NAME[String(outline.properties.kind)] ?? 'outline').toLowerCase()}”.` : 'The map data has no outline of this hospital.'}</p>
    {outline && <div className="two"><button className="plain" disabled={busy} onClick={() => judge('verified')}>The outline is right</button><button className="plain" disabled={busy} onClick={() => judge('rejected')}>It is wrong</button></div>}<button className="link" onClick={() => setOpen(false)}>Close the form</button></fieldset>;
}
