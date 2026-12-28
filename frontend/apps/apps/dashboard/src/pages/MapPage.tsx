import type { Geo, HospitalPlace, LngLat } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Icon } from '../components/icons';
import { Card, Column, Facts, km, minutes, time, usePoll, Zoom } from '../components/ui';
import { roads, server } from '../config';
import { TRAFFIC_COLOR, type Coverage, type Spot, type TrafficState } from '../model/engine';
import { Simulation } from './Simulation';

type Mode = 'preview' | 'traffic' | 'sim';
const MODES: [Mode, string][] = [['preview', 'Routes'], ['traffic', 'Traffic'], ['sim', 'Simulation']];
const ACCESS: Record<string, string> = { entry_gate: 'Entry gate', exit_gate: 'Exit gate', emergency_dropoff: 'Emergency drop-off', approach_road: 'Approach road' };
export interface Ends { from: string; to: string; setFrom(id: string): void; setTo(id: string): void; list: HospitalPlace[]; features: Geo | null }
export const spots = (e: Ends, on = ''): Spot[] => e.list.map(h => ({ id: h.hospital_id, name: h.name, at: [h.campus.lon, h.campus.lat], tone: h.hospital_id === e.from ? 'from' : h.hospital_id === e.to ? 'to' : h.hospital_id === on ? 'on' : 'plain' }));

/** Three things that are never mixed: planned routes, live traffic of the map provider, and the simulation. */
export function MapPage({ role }: { role: string }) {
  const [mode, setMode] = useState<Mode>('preview'), [from, setFrom] = useState('H001'), [to, setTo] = useState('H002'), places = usePoll(() => server.hospitals(), 300000, []), gates = usePoll(() => server.features(), 3600000, []);
  const ends = useMemo<Ends>(() => ({ from, to, setFrom: id => { if (id === to) setTo(from); setFrom(id); }, setTo: id => { if (id === from) setFrom(to); setTo(id); }, list: places.data ?? [], features: gates.data }), [from, to, places.data, gates.data]);
  const tabs = <div className="seg tabs3" role="group" aria-label="What to show">{MODES.map(([v, t]) => <button key={v} aria-pressed={mode === v} onClick={() => setMode(v)}>{t}</button>)}</div>;
  if (!places.data) return <div className="cols"><Column side="left"><Card name="Routes and traffic" icon="route" fixed>{places.error ? <><p className="err" role="alert">{places.error}</p><button className="plain" onClick={() => void places.again()}>Try again</button></> : <p role="status">Loading the hospitals</p>}</Card></Column></div>;
  return mode === 'preview' ? <Preview ends={ends} tabs={tabs} role={role} /> : mode === 'traffic' ? <Traffic ends={ends} tabs={tabs} /> : <Simulation key={`${from}${to}`} ends={ends} tabs={tabs} />;
}
export function EndsForm({ e, disabled }: { e: Ends; disabled?: boolean }) {
  const pick = (label: string, v: string, set: (id: string) => void) => <label>{label}<select value={v} disabled={disabled} onChange={x => set(x.target.value)}>{e.list.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>;
  return <div className="ends">{pick('From (A)', e.from, e.setFrom)}{pick('To (B)', e.to, e.setTo)}<button className="plain" disabled={disabled} onClick={() => e.setFrom(e.to)}>Swap A and B</button></div>;
}

function Preview({ ends, tabs, role }: { ends: Ends; tabs: React.ReactNode; role: string }) {
  const { map } = useMap(), [way, setWay] = useState(0), [q, setQ] = useState(''), [open, setOpen] = useState(''), { data, error, again, setData } = usePoll(() => server.compare(ends.from, ends.to), 60000, [ends.from, ends.to]);
  const plan = data && data.origin === ends.from && data.destination === ends.to ? data : null, routes = plan?.routes ?? [], main = routes[way] ?? routes[0], place = ends.list.find(h => h.hospital_id === open);
  useEffect(() => { setWay(0); setData(null); }, [ends.from, ends.to, setData]);
  useEffect(() => { if (main) map.fit(main.coords.map(([a, b]) => [b, a])); }, [plan?.origin, plan?.destination, main?.id]);
  const pick = useCallback((_: string, id: string) => setOpen(id), []);
  useScene(useMemo(() => ({ hospitals: spots(ends, open), features: ends.features, onPick: pick, lines: [...routes.map(r => ({ id: `way${r.id}`, line: r.coords.map(([a, b]) => [b, a] as LngLat), tone: r === main ? 'main' as const : 'other' as const })), ...(plan?.closed ?? []).map((l, n) => ({ id: `shut${n}`, line: l.map(([a, b]) => [b, a] as LngLat), tone: 'closed' as const }))] }), [ends, open, plan, main, pick]));
  const show = (h: HospitalPlace) => { setOpen(h.hospital_id); map.focus([h.campus.lon, h.campus.lat], 16.4); }, found = ends.list.filter(h => `${h.name} ${h.address}`.toLowerCase().includes(q.trim().toLowerCase()));
  return <div className="cols" data-mode="preview">
    <Column side="left"><Card name="Route preview" sub="Not for driving" icon="route" fixed>{tabs}<EndsForm e={ends} /></Card>
      <Card name="Hospitals" sub={`${ends.list.length} in Gurugram`} icon="hospital"><label>Find a hospital<input type="search" value={q} onChange={e => setQ(e.target.value)} /></label><div className="queue">{found.map(h => <button key={h.hospital_id} className="inc" aria-pressed={h.hospital_id === open} onClick={() => show(h)}><b>{h.name}</b><span className="soft">{h.address}</span></button>)}{!found.length && <p>No hospital matches.</p>}</div></Card></Column>
    <Column side="right">
      <Card name="Ways" sub={plan ? `${routes.length} found` : error ? 'Not available' : 'Looking for ways'} icon="route" fixed>
        {error && <><p className="err" role="alert">{error}</p><button className="plain" onClick={() => void again()}>Try again</button></>}
        {plan?.advice.map(a => <p key={a.kind} className={`note ${a.kind}`}>{a.text}</p>)}
        <div className="queue">{routes.map((r, n) => <button key={r.id} className="inc" aria-pressed={r === main} onClick={() => setWay(n)}><span className="inrow"><b>{minutes(r.eta_s)}</b><span className="tag">{km(r.metres)}</span></span><span className="soft">{r.by.length ? `By ${r.by.join(', ')}` : 'By small roads'}</span><span className="soft">Between {minutes(r.eta_low_s)} and {minutes(r.eta_high_s)}{n > 0 && r.eta_s > routes[0].eta_s && `, ${minutes(r.eta_s - routes[0].eta_s)} longer`}</span>{r.gates > 0 && <span className="due small">{r.gates} gate{r.gates > 1 && 's'} on the way, not confirmed open</span>}</button>)}</div>
        {plan && <p className="soft small">{plan.speeds} Live traffic is not part of these times. Not checked for ambulances.</p>}</Card>
      {place && <section className="card review" aria-label="Hospital"><h2>{place.name}</h2><Facts rows={[['Number', place.hospital_id], ['Address', place.address], ['Phone', place.contact_phone], ['Emergency', place.emergency_phone], ['Service', place.published_service], ['Beds', place.bed_availability === 'unknown' ? 'Not known' : place.bed_availability]]} />
        <h3>Ambulance access</h3><dl className="facts">{Object.entries(place.access).map(([k, a]) => <div key={k} style={{ display: 'contents' }}><dt>{ACCESS[k] ?? k.replaceAll('_', ' ')}</dt><dd className={a?.status === 'verified' ? 'okay' : ''}>{a?.status === 'verified' ? `Checked${a.verified_on ? ` on ${a.verified_on}` : ''}` : a?.status === 'rejected' ? 'Checked, not usable' : 'Not checked'}</dd></div>)}</dl>
        <p className="soft small">Zoom in to see possible gates. They come from map data, and nobody has confirmed them.</p>
        <div className="two"><button className="plain" onClick={() => ends.setFrom(place.hospital_id)}>From here</button><button className="plain" onClick={() => ends.setTo(place.hospital_id)}>To here</button></div>
        {role === 'operator' && <a className="btn plain" href="./gurugram/">Check the entrances</a>}<button className="link" onClick={() => setOpen('')}>Close</button></section>}
    </Column><Zoom /></div>;
}

const LEVEL = { low: 'Moving well', moderate: 'Some traffic', heavy: 'Heavy', severe: 'Very heavy', closed: 'Closed' } as const;
const NEAR: [string, LngLat][] = [['NH-48', [77.0555, 28.4615]], ['Cyber City', [77.0885, 28.495]], ['IFFCO Chowk', [77.0722, 28.4722]], ['Rajiv Chowk', [77.0334, 28.4458]], ['Sohna Road', [77.0389, 28.4233]], ['Golf Course Road', [77.0997, 28.448]]];
const BIG = new Set(['motorway', 'trunk', 'primary', 'secondary']);
/** What Mapbox says about traffic now. It is only shown: no route in RAAHI uses it. */
function Traffic({ ends, tabs }: { ends: Ends; tabs: React.ReactNode }) {
  const { map, flat } = useMap(), [on, setOn] = useState(true), [feed, setFeed] = useState<TrafficState>({ state: 'loading', at: 0 }), [cover, setCover] = useState<Coverage | null>(null), [big, setBig] = useState<LngLat[][]>([]), [at, setAt] = useState('');
  useEffect(() => { roads().then(g => setBig(g.features.filter(f => BIG.has(String(f.properties.kind)) && f.geometry.type === 'LineString').map(f => f.geometry.coordinates as LngLat[]))).catch(() => {}); }, []);
  const heard = useCallback((s: TrafficState) => { setFeed(s); setCover(s.state === 'shown' || s.state === 'nothing' ? map.coverage(big) : null); }, [map, big]);
  useScene(useMemo(() => ({ hospitals: spots({ ...ends, from: '', to: '' }), features: ends.features, traffic: on && !flat, onTraffic: heard }), [ends, on, flat, heard]));
  const sector = (id: string, name: string): [string, LngLat][] => ends.list.filter(h => h.hospital_id === id).map(h => [name, [h.campus.lon, h.campus.lat]]), all = [...NEAR, ...sector('H001', 'Sector 38'), ...sector('H002', 'Sector 44'), ...sector('H003', 'Sector 51')];
  const share = cover && cover.checked ? Math.round((cover.known / cover.checked) * 100) : null, again = () => { setOn(false); setTimeout(() => setOn(true), 60); };
  const state = flat ? ['Not available', 'Live traffic needs the Mapbox map.', 'critical'] : !on ? ['Off', 'Traffic is hidden.', ''] : feed.state === 'failed' ? ['Not available', 'Mapbox did not send traffic. This does not mean that the roads are clear.', 'critical'] : feed.state === 'loading' ? ['Loading', 'Asking Mapbox.', ''] : feed.state === 'nothing' ? ['No information here', 'Mapbox knows nothing about the roads in view.', 'urgent'] : ['Live from Mapbox', 'Real provider data.', 'good'];
  return <div className="cols" data-mode="traffic" data-feed={feed.state} data-share={share ?? ''} data-levels={cover ? JSON.stringify(cover.levels) : ''} data-place={at}>
    <Column side="left"><Card name="Live traffic" sub="Only to look at" icon="road" fixed>{tabs}<div className="queue places">{all.map(([name, p]) => <button key={name} className="inc" aria-pressed={at === name} onClick={() => { setAt(name); setCover(null); map.focus(p, 14.6); }}><b>{name}</b></button>)}</div></Card></Column>
    <Column side="right"><section className="card" aria-label="Live traffic"><div className="cardhead"><span className="tile"><Icon name="feed" /></span><div><h2>Traffic now</h2><p>{state[1]}</p></div><button className="switch" role="switch" aria-checked={on} aria-label="Show live traffic" disabled={flat} onClick={() => setOn(!on)}><i /></button></div>
      <span className={`tag ${state[2]}`} role="status">{state[0]}</span>
      <ul className="legend">{(Object.keys(LEVEL) as (keyof typeof LEVEL)[]).map(l => <li key={l}><i className={l} style={{ background: TRAFFIC_COLOR[l] }} />{LEVEL[l]}</li>)}<li><i className="none" />No colour: no information. Small streets get their colour when you zoom in.</li></ul>
      {on && share !== null && <><div className="track big"><i style={{ width: `${share}%` }} /></div><p><b>{share}%</b> of the main roads in view have information. {share < 100 && `Nothing is known about the other ${100 - share}%. They may be busy.`}</p></>}
      <Facts rows={[['Last checked', feed.at && on ? time(new Date(feed.at).toISOString()) : '--:--'], ['Renewed', 'About every 8 minutes by Mapbox']]} />
      <button className="plain" disabled={!on || flat} onClick={again}>Check again</button>
      <p className="soft small">Each side of a road has its own colour. Routes in RAAHI do not use this traffic, and it must not guide an emergency drive.</p></section></Column><Zoom /></div>;
}
