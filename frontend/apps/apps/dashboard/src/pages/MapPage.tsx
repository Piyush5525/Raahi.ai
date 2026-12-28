import { errorText, toLine, type Geo, type HospitalPlace, type LatLon, type LngLat, type MapplsTimes, type PlanAdvice, type PlanWay, type StatusReport } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Legend } from '../components/MapMenu';
import { ago, Card, Cols, Column, Facts, km, minutes, time, usePoll, useRun, Zoom } from '../components/ui';
import { roads, server } from '../config';
import { HAS_TRAFFIC, MAP_NAME, TRAFFIC_COLOR, type Coverage, type Line, type Mark, type Spot } from '../model/engine';
import { EntranceCheck } from './EntranceCheck';

const ACCESS: Record<string, string> = { entry_gate: 'Entry gate', exit_gate: 'Exit gate', emergency_dropoff: 'Emergency drop-off', approach_road: 'Approach road' };
const KINDS: Record<string, string> = { accident: 'Accident', blockage: 'Road blocked', breakdown: 'Broken-down vehicle', congestion: 'Heavy traffic', signal_fault: 'Traffic light fault', other: 'Road problem' };
const NEAR: [string, LngLat][] = [['NH-48', [77.0555, 28.4615]], ['Cyber City', [77.0885, 28.495]], ['IFFCO Chowk', [77.0722, 28.4722]], ['City Centre', [77.0725, 28.4593]], ['Sohna Road', [77.0389, 28.4233]], ['Golf Course Road', [77.0997, 28.448]]];
const BIG = new Set(['motorway', 'trunk', 'primary', 'secondary']), OLD_MS = 5 * 60000;

/** A way to show, whoever worked it out. `calm` and `delay` only exist where the provider gives both times for the same way. */
interface Way extends Omit<PlanWay, 'path' | 'calm_seconds' | 'delay_s'> { line: LngLat[]; calm: number | null; delay: number | null; between: [number, number] | null; gates: number }
interface View { key: string; source: 'google' | 'mapbox' | 'own'; name: string; at: number; ways: Way[]; pick: number; advice: (PlanAdvice | { kind: string; text: string; route?: number })[]; calmKind: string; ok: boolean }
const NAME = { google: 'Google', mapbox: 'Mapbox', own: 'RAAHI’s own engine' };

/** Ways from the provider of the map on the screen, asked for once; again by hand, or when the status of a road changes. */
function useWays(source: View['source'], from: string, to: string, mark: string | undefined) {
  const key = `${source}|${from}|${to}`, [view, setView] = useState<View | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(''), [way, setWay] = useState(0), round = useRef(0), seen = useRef(mark), mine = view?.key === key ? view : null, shown = mine?.ways.find(w => w.id === way) ?? mine?.ways[0];
  const ask = useCallback(async (keep?: LngLat[]) => {
    const n = ++round.current; setBusy(true); setError('');
    try {
      let v: View;
      if (source === 'own') {
        const c = await server.compare(from, to), least = Math.min(...c.routes.map(r => r.metres));
        v = { key, source, name: NAME.own, at: Date.now(), pick: c.routes[0]?.id ?? 0, ok: c.routes.length > 0, calmKind: '', advice: c.advice, ways: c.routes.map(r => ({ id: r.id, shortest: r.metres === least, by: r.by, metres: r.metres, seconds: r.eta_s, calm: null, delay: null, between: [r.eta_low_s, r.eta_high_s], line: toLine(r.coords), warnings: r.warnings, traffic: [], unknown_share: null, jam_share: null, incidents: [], blocked_by: [], blocked_sure: true, doubtful: [], gates: r.gates })) };
      } else {
        const every = Math.ceil((keep?.length ?? 0) / 390) || 1, p = await server.plan(source, from, to, (keep ?? []).filter((_, i, a) => i % every === 0 || i === a.length - 1).map(([x, y]) => [y, x] as LatLon));
        v = { key, source, name: p.provider_name, at: Date.parse(p.calculated_at), pick: p.current ?? p.routes[0]?.id ?? 0, ok: p.routes.length > 0, calmKind: p.calm_kind, advice: p.advice, ways: p.routes.map(({ path, calm_seconds, delay_s, ...r }) => ({ ...r, line: toLine(path), calm: calm_seconds, delay: delay_s, between: null, gates: 0 })) };
      }
      if (n === round.current) { setView(v); setWay(v.pick); }
    } catch (e) { if (n === round.current) setError(errorText(e)); }
    if (n === round.current) setBusy(false);
  }, [key, source, from, to]);
  useEffect(() => { void ask(); return () => { round.current++; }; }, [ask]);
  // a road was closed, limited or opened: one new question, with the way on the screen, so that it changes only for a reason
  useEffect(() => { if (mark === undefined || mark === seen.current) return; const first = seen.current === undefined; seen.current = mark; if (!first) void ask(shown?.line); }, [mark]);
  return { view: mine, shown, busy, error, setWay, again: () => ask(shown?.line) };
}
const cut = (w: Way): Line[] => w.traffic.filter(t => t.level !== 'unknown').map((t, n) => ({ id: `seg${n}`, line: w.line.slice(t.from, t.to + 1), tone: 'seg', color: TRAFFIC_COLOR[t.level as 'low'] }));
/** Who said it, and how sure it is. A decision of the authority and one of our operator are never the same words. */
export function standing(r: StatusReport): [string, string] {
  const who = r.decided_by === 'authority' ? 'confirmed by the traffic authority' : 'verified by an operator';
  if (r.status === 'reopened') return [r.decided_by ? `Solved: open again, ${who}` : 'Solved: open again', 'good'];
  if (r.road_state === 'closed') return [`Closed, ${who}`, 'critical'];
  if (r.road_state === 'partial') return [`Partly blocked, ${who}`, 'urgent'];
  if (r.status === 'needs_review') return ['The reports disagree', 'urgent'];
  return r.status === 'verified' ? ['More than one report, no decision yet', 'urgent'] : ['Not checked: one person’s report', ''];
}
const STATE = { closed: 'closed', partial: 'partial', warning: 'uncertain', clear: 'open' } as const;

/** One workspace: the ways between two hospitals, live traffic, road reports and the hospitals, on whichever map is chosen. */
export function MapPage({ role }: { role: string }) {
  const { map, kind, traffic, layers } = useMap(), places = usePoll(() => server.hospitals(), 300000, []), gates = usePoll<Geo>(() => server.features(), 3600000, []), now = usePoll(() => server.roadStatus(), 15000, []);
  const [ends, setEnds] = useState<[string, string]>(() => { try { const e = JSON.parse(sessionStorage.getItem('raahi.ends') ?? '') as [string, string]; if (e.length === 2 && e[0] !== e[1]) return e; } catch { /* the first time */ } return ['H001', 'H002']; }), [from, to] = ends, [own, setOwn] = useState(false), [open, setOpen] = useState(''), [report, setReport] = useState(''), [q, setQ] = useState(''), [spot, setSpot] = useState<LngLat | null>(null);
  const put = (a: string, b: string) => { if (a === b) return; setEnds([a, b]); try { sessionStorage.setItem('raahi.ends', JSON.stringify([a, b])); } catch { /* private window */ } };
  const setFrom = (id: string) => (id === to ? put(to, from) : put(id, to)), setTo = (id: string) => (id === from ? put(to, from) : put(from, id));
  const source = own || kind === 'osm' || kind === 'cesium' ? 'own' : kind, { view, shown, busy, error, setWay, again } = useWays(source, from, to, now.data?.mark), list = places.data ?? [], place = list.find(h => h.hospital_id === open), name = (id: string) => list.find(h => h.hospital_id === id)?.name ?? id;
  useEffect(() => setOwn(false), [kind]);
  const reports = now.data?.reports ?? [], marks = now.data?.obstructions ?? [];
  const spots = useMemo<Spot[]>(() => list.map(h => ({ id: h.hospital_id, name: h.name, at: [h.campus.lon, h.campus.lat], tone: h.hospital_id === from ? 'from' : h.hospital_id === to ? 'to' : h.hospital_id === open ? 'on' : 'plain' })), [places.data, from, to, open]);
  const pins = useMemo<Mark[]>(() => reports.map(r => ({ id: r.id, road: r.road, status: STATE[r.road_state as 'closed'] ?? 'uncertain', needsReview: false, path: [[r.lon, r.lat], [r.lon, r.lat]] })), [now.data]);
  const pick = useCallback((k: string, id: string) => { if (k === 'hospital') { setOpen(id); setReport(''); } if (k === 'incident') { setReport(id); } }, []), onPlace = useCallback((p: LngLat) => setSpot(p), []);
  useScene(useMemo(() => ({
    hospitals: spots, features: gates.data, incidents: pins, selected: report, onPick: pick, onPlace, pin: role === 'operator' && open ? spot : null,
    lines: [...(view?.ways ?? []).map(w => ({ id: `way${w.id}`, line: w.line, tone: w === shown ? 'main' as const : 'other' as const })), ...(shown ? cut(shown) : []), ...marks.filter(m => m.kind !== 'warning').map((m, n) => ({ id: `mark${n}`, line: toLine(m.line), tone: m.kind === 'closed' ? 'closed' as const : 'slow' as const }))],
  }), [spots, gates.data, pins, report, pick, onPlace, view, shown, now.data, spot, open, role]));
  const ends_ = list.filter(h => h.hospital_id === from || h.hospital_id === to).map(h => [h.campus.lon, h.campus.lat] as LngLat);
  useEffect(() => { const l = view?.ways.flatMap(w => w.line) ?? []; const t = setTimeout(() => { if (l.length || ends_.length) map.fit(l.length ? l : ends_); }, 60); return () => clearTimeout(t); }, [view?.key, view?.at, places.data === null]);
  const show = (h: HospitalPlace) => { setOpen(h.hospital_id); setReport(''); setSpot(null); map.focus([h.campus.lon, h.campus.lat], 16.4); };

  if (!places.data) return <Cols title="Routes and traffic"><Column side="left"><Card name="Routes and traffic" icon="route" fixed>{places.error ? <><p className="err" role="alert">{places.error}</p><button className="plain" onClick={() => void places.again()}>Try again</button></> : <p role="status">Loading the hospitals</p>}</Card></Column></Cols>;
  const found = list.filter(h => `${h.name} ${h.address}`.toLowerCase().includes(q.trim().toLowerCase())), old = view && Date.now() - view.at > OLD_MS, field = (label: string, v: string, set: (id: string) => void) => <label>{label}<select value={v} onChange={x => set(x.target.value)}>{list.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>;
  const live = source !== 'own';
  return <Cols title={shown ? `${minutes(shown.seconds)}, ${km(shown.metres)} to ${name(to)}` : 'Routes and traffic'} data-mode="map" data-source={source} data-ways={view ? String(view.ways.length) : undefined}>
    <Column side="left">
      <Card name="From and to" sub="A preview. Not for driving" icon="route" fixed><div className="ends">{field('From (A)', from, setFrom)}{field('To (B)', to, setTo)}<button className="plain" onClick={() => put(to, from)}>Swap A and B</button></div></Card>
      <Reports data={reports} error={now.error} at={now.data?.as_of} chosen={report} mapbox={kind === 'mapbox'} role={role} onPick={r => { setReport(r.id); setOpen(''); map.focus([r.lon, r.lat], 15.5); }} />
      <Card name="Hospitals" sub={`${list.length} in Gurugram`} icon="hospital"><label>Find a hospital<input type="search" value={q} onChange={e => setQ(e.target.value)} /></label><div className="queue">{found.map(h => <button key={h.hospital_id} className="inc" aria-pressed={h.hospital_id === open} onClick={() => show(h)}><b>{h.name}</b><span className="soft">{h.address}</span></button>)}{!found.length && <p>No hospital matches.</p>}</div></Card>
      <Card name="Go to a place" sub="To look at its traffic" icon="road"><div className="queue places">{NEAR.map(([n, p]) => <button key={n} className="inc" onClick={() => map.focus(p, 14.6)}><b>{n}</b></button>)}</div></Card>
    </Column>
    <Column side="right">
      <Card name="Ways" sub={busy ? `Asking ${NAME[source]}` : view ? `${view.ways.length} from ${NAME[source]}` : 'Not available'} icon="route" fixed>
        <p className={`tag wrap ${live ? 'good' : ''}`}>{live ? 'These times count live traffic' : 'Assumed speeds. Traffic is not counted'}</p>
        {error && <><p className="err" role="alert">{error}</p><button className="plain" onClick={() => void again()}>Try again</button></>}
        {old && !busy && <p className="note" role="status">These times are from {time(new Date(view.at).toISOString())}. Traffic may have changed. <button className="link" onClick={() => void again()}>Ask again</button></p>}
        {view?.advice.map((a, n) => <div key={n} className={`note ${a.kind}`} data-advice={a.kind}>{a.text}{a.kind === 'faster' && a.route !== undefined && a.route !== shown?.id && <button className="plain" onClick={() => setWay(a.route!)}>Show it</button>}</div>)}
        {live && !busy && (error || view && !view.ok) && <button className="plain" onClick={() => setOwn(true)}>Show RAAHI’s own ways, with assumed speeds</button>}{own && <button className="plain" onClick={() => setOwn(false)}>Ask {MAP_NAME[kind]} again, with traffic</button>}
        <div className="queue">{view?.ways.map((w, n) => <button key={w.id} className="inc way" aria-pressed={w === shown} onClick={() => setWay(w.id)}>
          <span className="inrow"><b className="mins">{minutes(w.seconds)}</b><span className="tag">{km(w.metres)}</span></span><span className="soft">{w.by.length ? `By ${w.by.join(', ')}` : 'By small roads'}</span>
          <span className="tags">{n === 0 && !w.blocked_by.length && view.ways.length > 1 && <span className="tag good">{live ? 'Least time now' : 'Least assumed time'}</span>}{w.shortest && <span className="tag">Shortest distance</span>}{w.blocked_by.length > 0 && <span className="tag critical">{w.blocked_sure ? 'Closed road on it' : 'Closed road on or beside it'}</span>}{w.incidents.length > 0 && <span className="tag urgent">{w.incidents.length} reported by {NAME[source]}</span>}</span>
          {w.delay !== null && <span className={w.delay > 60 ? 'due small' : 'soft small'}>{w.delay > 60 ? `Traffic adds ${minutes(w.delay)}` : w.delay < -60 ? `${minutes(-w.delay)} less than ${view.calmKind.startsWith('without') ? 'without traffic' : 'usual'}` : view.calmKind.startsWith('without') ? 'Traffic adds almost nothing' : 'About as long as usual'}</span>}{w.between && <span className="soft small">Between {minutes(w.between[0])} and {minutes(w.between[1])}</span>}{w.gates > 0 && <span className="due small">{w.gates} gate{w.gates > 1 && 's'} on the way, not confirmed open</span>}</button>)}{busy && !view && <p role="status">Looking for ways</p>}</div>
        {shown && view && <details open><summary>About the chosen way</summary><Facts rows={[['Time', `${minutes(shown.seconds)}${live ? ', with traffic' : ', assumed'}`], [view.calmKind.startsWith('without') ? 'Without traffic' : 'Usual now', shown.calm !== null && minutes(shown.calm)], ['Traffic', shown.unknown_share === null ? (live ? 'Counted. Google does not say for how much of the way' : 'Not counted') : `Known for ${Math.round((1 - shown.unknown_share) * 100)}% of it${shown.jam_share ? `, heavy on ${Math.round(shown.jam_share * 100)}%` : ''}`], ['On the way', [...shown.blocked_by.map(r => `${r}: closed`), ...shown.doubtful.map(r => `${r}: to be checked`), ...shown.incidents.map(i => i.description || i.category)].join('. ') || 'No report known'], ['Entrances', 'Not verified. The way ends near the hospital'], ['From', view.name], ['Worked out', `${time(new Date(view.at).toISOString())}`]]} /></details>}
        <button className="plain" disabled={busy} onClick={() => void again()}>Ask again now</button>
        <p className="soft small">{live ? `${NAME[source]} works out these ways for ordinary cars. They stay on this map and are not stored.` : 'RAAHI’s engine uses OpenStreetMap roads and an assumed speed for each kind of road.'} No way here is checked for ambulances.</p></Card>
      {!HAS_TRAFFIC[kind] && <Mappls key={`${from}${to}`} from={from} to={to} />}
      {place && <section className="card review" aria-label="Hospital"><h2>{place.name}</h2><Facts rows={[['Number', place.hospital_id], ['Address', place.address], ['Phone', place.contact_phone ?? 'Not known'], ['Emergency', place.emergency_phone ?? 'Not known'], ['Service', place.published_service], ['Beds', place.bed_availability === 'unknown' ? 'Not known' : place.bed_availability], ['Reviewed', place.reviewed_on ?? 'Not yet']]} />
        <h3>Ambulance access</h3><dl className="facts">{Object.entries(place.access).map(([k, a]) => <div key={k} style={{ display: 'contents' }}><dt>{ACCESS[k] ?? k.replaceAll('_', ' ')}</dt><dd className={a?.status === 'verified' ? 'okay' : ''}>{a?.status === 'verified' ? `Checked${a.verified_on ? ` on ${a.verified_on}` : ''}` : a?.status === 'rejected' ? 'Checked, not usable' : 'Not verified'}</dd></div>)}</dl>
        <p className="soft small">Zoom in to see possible gates. They come from map data, and nobody has confirmed them.</p>
        <div className="two"><button className="plain" onClick={() => setFrom(place.hospital_id)}>From here</button><button className="plain" onClick={() => setTo(place.hospital_id)}>To here</button></div>
        {role === 'operator' && <EntranceCheck key={place.hospital_id} place={place} features={gates.data} spot={spot} onSaved={() => void places.again()} />}<button className="link" onClick={() => { setOpen(''); setSpot(null); }}>Close</button></section>}
      <Card name="Traffic colours" sub={HAS_TRAFFIC[kind] ? `Live from ${MAP_NAME[kind]}` : 'Not on this map'} icon="feed"><Legend />{kind === 'mapbox' && layers.traffic && <Share at={traffic.at} state={traffic.state} />}</Card>
    </Column><Zoom /></Cols>;
}

function Reports({ data, error, at, chosen, mapbox, role, onPick }: { data: StatusReport[]; error: string; at?: string; chosen: string; mapbox: boolean; role: string; onPick(r: StatusReport): void }) {
  const near = [...data].sort((a, b) => Number(b.road_state === 'closed') - Number(a.road_state === 'closed') || a.age_s - b.age_s);
  return <Card name="Road reports" sub={!at ? (error ? 'Not available' : 'Loading') : error ? `Old list, from ${time(at)}` : `${data.filter(r => r.status !== 'reopened').length} open`} icon="bell">
    {error && <p className="err" role="alert">{error}{at && ' This list may be old.'}</p>}
    <div className="queue">{near.map(r => { const [words, tone] = standing(r); return <button key={r.id} className="inc" aria-pressed={r.id === chosen} onClick={() => onPick(r)}><b>{r.road}</b><span className={`tag wrap ${tone}`}>{words}</span><span className="soft">{KINDS[r.type] ?? 'Road problem'}, {r.direction === 'unknown' ? 'direction not known' : r.direction === 'both' ? 'both directions' : `towards ${r.direction}`}, {ago(r.age_s)}</span></button>; })}</div>
    {at && !data.length && !error && <p>Nobody has reported a problem in RAAHI. That does not mean that every road is free.</p>}
    <p className="soft small">Only reports made in RAAHI. No provider of accidents or closures for the whole city is connected.{mapbox && ' Mapbox names problems only along a way that was asked for.'} {(role === 'operator' || role === 'authority') && <a href="#/roads">Check the reports</a>}</p></Card>;
}
/** How much of the main roads in view has a colour, by length. A share is given only where it can be measured. */
function Share({ at, state }: { at: number; state: string }) {
  const { map } = useMap(), [big, setBig] = useState<LngLat[][]>([]), [c, setC] = useState<Coverage | null>(null);
  useEffect(() => { roads().then(g => setBig(g.features.filter(f => BIG.has(String(f.properties.kind))).flatMap(f => (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) as LngLat[][]))).catch(() => {}); }, []);
  useEffect(() => setC(state === 'shown' || state === 'nothing' ? map.coverage(big) : null), [at, state, big, map]);
  if (!c || c.km < 0.5) return <p className="soft small" data-share="">Zoom in to a part of the city to measure how much of its main roads has a colour.</p>;
  const share = Math.round((c.knownKm / c.km) * 100);
  return <div data-share={share} data-km={c.km.toFixed(2)}><div className="track big"><i style={{ width: `${share}%` }} /></div><p className="small"><b>{c.knownKm.toFixed(1)} of {c.km.toFixed(1)} km</b> of main road in view has a colour in at least one direction. This counts colours. It does not say that they are right.</p></div>;
}
/** Mappls' numbers, only when somebody asks, because each question counts against its free allowance. */
function Mappls({ from, to }: { from: string; to: string }) {
  const [t, setT] = useState<MapplsTimes | null>(null), { busy, error, run } = useRun();
  return <Card name="Traffic delay" sub="Numbers from Mappls" icon="feed"><button className="plain" disabled={busy} onClick={() => void run(async () => setT(await server.mappls(from, to)))}>{busy ? 'Asking Mappls' : 'Ask Mappls how much traffic adds'}</button>{error && <p className="err" role="alert">{error}</p>}
    {t && <><Facts rows={[['Without traffic', t.calm ? `${minutes(t.calm.seconds)}, ${km(t.calm.metres)}` : `Not given: ${t.calm_why || t.calm_state}`], ['With traffic now', t.traffic ? `${minutes(t.traffic.seconds)}, ${km(t.traffic.metres)}` : `Not given: ${t.traffic_why || t.traffic_state}`], ['Traffic adds', t.comparable && t.delay_s !== null ? (t.delay_s < 30 ? 'Nothing to speak of' : minutes(t.delay_s)) : 'Cannot be said'], ['Asked', time(t.asked_at)]]} />{t.note && <p className="small">{t.note}</p>}<p className="soft small">Mappls adds the traffic to its usual way. It does not look for a way with less traffic, and its way may differ from the ones above.</p></>}</Card>;
}
