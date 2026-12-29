import { errorText, toLine, type Geo, type HospitalPlace, type LatLon, type LngLat, type MapplsTimes, type PlanAdvice, type PlanWay, type StatusReport, reportStage } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Legend, MapKey } from '../components/MapMenu';
import { Directions } from '../components/Directions';
import { Icon } from '../components/icons';
import { ago, Card, Cols, Column, Facts, km, minutes, time, Tip, usePoll, useRun, Zoom } from '../components/ui';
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
const NAME = { google: 'Google', mapbox: 'Mapbox', own: 'RAAHI route engine' };

/** Ways from the provider of the map on the screen, asked for once; again by hand, or when the status of a road changes. */
function useWays(source: View['source'], from: string, to: string, mark: string | undefined) {
  const key = `${source}|${from}|${to}`, [view, setView] = useState<View | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(''), [way, setWay] = useState(0), round = useRef(0), seen = useRef(mark), mine = view?.key === key ? view : null, shown = mine?.ways.find(w => w.id === way) ?? mine?.ways[0];
  const ask = useCallback(async (keep?: LngLat[]) => {
    const n = ++round.current; setBusy(true); setError('');
    try {
      let v: View;
      if (source === 'own') {
        const c = await server.compare(from, to), least = Math.min(...c.routes.map(r => r.metres));
        v = { key, source, name: NAME.own, at: Date.now(), pick: (c.routes.find(r => r.chosen) ?? c.routes[0])?.id ?? 0, ok: c.routes.length > 0, calmKind: '', advice: c.advice, ways: c.routes.map(r => ({ id: r.id, shortest: r.metres === least, by: r.by, metres: r.metres, seconds: r.eta_s, calm: null, delay: null, between: [r.eta_low_s, r.eta_high_s], line: toLine(r.coords), steps: r.steps, warnings: r.warnings, traffic: [], unknown_share: null, coverage: null, jam_share: null, incidents: [], blocked_by: [], blocked_sure: true, doubtful: [], gates: r.gates })) };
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
  if (r.status === 'verified') return r.road_state === 'clear' ? [`Checked: road open, ${who}`, 'good'] : ['Checked, still uncertain', 'urgent'];
  return ['Unverified report', 'info'];
}
const toneOf = (r: StatusReport) => { const s = reportStage({ ...r, decided: r.decided_by !== null }); return s === 'closed' || s === 'partial' ? s : s === 'open' || s === 'reopened' ? 'open' : 'uncertain'; };
/** Why a way is not certain: an unchecked report or a partly blocked road on it. Gates are said by themselves. */
const doubts = (w: Way) => [...w.doubtful.map(r => `${r}: to be checked`), ...w.warnings.filter(t => /^(partly blocked|unconfirmed report)/i.test(t)).map(t => t.replace(/: .*$/, '').replace(/^./, c => c.toUpperCase()))];

/** One workspace: the routes between two hospitals, live traffic, road reports and the hospitals, on whichever map is chosen. */
export function MapPage({ role }: { role: string }) {
  const { map, kind, traffic, layers, config, why, choose } = useMap(), places = usePoll(() => server.hospitals(), 300000, []), gates = usePoll<Geo>(() => server.features(), 3600000, []), now = usePoll(() => server.roadStatus(), 15000, []);
  const [ends, setEnds] = useState<[string, string]>(() => { try { const e = JSON.parse(sessionStorage.getItem('raahi.ends') ?? '') as [string, string]; if (e.length === 2 && e[0] !== e[1]) return e; } catch { /* the first time */ } return ['H001', 'H002']; }), [from, to] = ends, [own, setOwn] = useState(false), [open, setOpen] = useState(''), [report, setReport] = useState(''), [q, setQ] = useState(''), [spot, setSpot] = useState<LngLat | null>(null);
  const put = (a: string, b: string) => { if (a === b) return; setEnds([a, b]); try { sessionStorage.setItem('raahi.ends', JSON.stringify([a, b])); } catch { /* private window */ } };
  const setFrom = (id: string) => (id === to ? put(to, from) : put(id, to)), setTo = (id: string) => (id === from ? put(to, from) : put(from, id));
  const source = own || (kind !== 'google' && kind !== 'mapbox') ? 'own' : kind, { view, shown, busy, error, setWay, again } = useWays(source, from, to, now.data?.mark), list = places.data ?? [], place = list.find(h => h.hospital_id === open), name = (id: string) => list.find(h => h.hospital_id === id)?.name ?? id;
  useEffect(() => setOwn(false), [kind]);
  const reports = now.data?.reports ?? [], marks = now.data?.obstructions ?? [];
  const spots = useMemo<Spot[]>(() => list.map(h => ({ id: h.hospital_id, name: h.name, at: [h.campus.lon, h.campus.lat], tone: h.hospital_id === from ? 'from' : h.hospital_id === to ? 'to' : h.hospital_id === open ? 'on' : 'plain' })), [places.data, from, to, open]);
  const pins = useMemo<Mark[]>(() => reports.map(r => ({ id: r.id, road: r.road, status: toneOf(r), needsReview: false, path: [[r.lon, r.lat], [r.lon, r.lat]] })), [now.data]);
  const pick = useCallback((k: string, id: string) => { if (k === 'hospital') { setOpen(id); setReport(''); } if (k === 'incident') { setReport(id); } }, []), onPlace = useCallback((p: LngLat) => setSpot(p), []), onLine = useCallback((id: string) => { if (id.startsWith('way')) setWay(Number(id.slice(3))); }, [setWay]);
  useScene(useMemo(() => ({
    hospitals: spots, features: gates.data, incidents: pins, selected: report, onPick: pick, onPlace, onLine, pin: role === 'operator' && open ? spot : null,
    lines: [...(view?.ways ?? []).map(w => ({ id: `way${w.id}`, line: w.line, tone: w === shown ? 'main' as const : 'other' as const, ...(w !== shown ? { tag: minutes(w.seconds) } : {}), ...(w.blocked_by.length ? { color: '#b3202c' } : {}), dash: w.blocked_by.length > 0 || doubts(w).length > 0 })), ...(shown ? cut(shown) : []), ...marks.filter(m => m.kind !== 'warning').map((m, n) => ({ id: `mark${n}`, line: toLine(m.line), tone: m.kind === 'closed' ? 'closed' as const : 'slow' as const }))],
  }), [spots, gates.data, pins, report, pick, onPlace, onLine, view, shown, now.data, spot, open, role]));
  // both hospitals and every alternative, always: the marks stand beside the road where a route ends
  const all = [...list.filter(h => h.hospital_id === from || h.hospital_id === to).map(h => [h.campus.lon, h.campus.lat] as LngLat), ...(view?.ways.flatMap(w => w.line) ?? [])];
  useEffect(() => { const t = setTimeout(() => { if (all.length) map.fit(all); }, 60); return () => clearTimeout(t); }, [view?.key, view?.at, from, to, places.data === null]);
  useEffect(() => map.settle(), [!!view, map]);
  const show = (h: HospitalPlace) => { setOpen(h.hospital_id); setReport(''); setSpot(null); map.focus([h.campus.lon, h.campus.lat], 16.4); };

  if (!places.data) return <Cols title="Routes and traffic"><Column side="left"><Card name="Routes and traffic" icon="route" fixed>{places.error ? <><p className="err" role="alert">{places.error}</p><button className="plain" onClick={() => void places.again()}>Try again</button></> : <p role="status">Loading the hospitals</p>}</Card></Column></Cols>;
  const found = list.filter(h => `${h.name} ${h.address}`.toLowerCase().includes(q.trim().toLowerCase())), old = view && Date.now() - view.at > OLD_MS, field = (label: string, v: string, set: (id: string) => void) => <label>{label}<select value={v} onChange={x => set(x.target.value)}>{list.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>;
  const other = !why.mapbox ? 'mapbox' as const : !why.google ? 'google' as const : null;
  const live = source !== 'own', stamp = view && time(new Date(view.at).toISOString()), via = (w: Way) => (w.by.length ? `Via ${w.by.join(', ')}` : 'Via local roads'), ordered = [...(view?.ways ?? [])].sort((a, b) => Number(!!a.blocked_by.length) - Number(!!b.blocked_by.length) || a.seconds - b.seconds), fastest = ordered.find(w => !w.blocked_by.length);
  const range = (w: Way) => w.between && `${minutes(w.between[0]).replace(' min', '')}–${minutes(w.between[1])}`, many = (view?.ways.length ?? 0) > 1;
  return <><MapKey has={{ other: !!view?.ways.some(w => w !== shown && !w.blocked_by.length && !doubts(w).length), doubt: !!view?.ways.some(w => w !== shown && !w.blocked_by.length && doubts(w).length), blocked: !!view?.ways.some(w => w.blocked_by.length), closed: marks.some(m => m.kind === 'closed'), partial: marks.some(m => m.kind === 'partial'), report: pins.some(p => p.status === 'uncertain') }} /><Cols title={shown ? `${minutes(shown.seconds)}${range(shown) ? ` (${range(shown)})` : ''} · ${km(shown.metres)}` : busy ? 'Calculating routes' : 'Routes and traffic'} first="right" data-mode="map" data-source={source} data-ways={view ? String(view.ways.length) : undefined}>
    <Column side="left">
      <Card name="Route planner" sub="Between two hospitals" icon="route" fixed><div className="ends">{field('From (A)', from, setFrom)}{field('To (B)', to, setTo)}<button className="plain" onClick={() => put(to, from)}>Swap hospitals</button></div></Card>
      <Reports data={reports} error={now.error} at={now.data?.as_of} chosen={report} mapbox={kind === 'mapbox'} role={role} onPick={r => { setReport(r.id); setOpen(''); map.focus([r.lon, r.lat], 15.5); }} />
      <Card name="Hospitals" sub={places.error ? 'Update failed' : places.data ? `${list.length} in Gurugram` : 'Loading'} icon="hospital">{places.error && <p role="alert" className="err">{places.error} <button className="link" onClick={() => void places.again()}>Retry</button></p>}<label>Find a hospital<input type="search" value={q} onChange={e => setQ(e.target.value)} /></label><div className="queue">{found.map(h => <button key={h.hospital_id} className="inc" aria-pressed={h.hospital_id === open} onClick={() => show(h)}><b>{h.name}</b><span className="soft">{h.address}</span></button>)}{places.data && !places.error && !found.length && <p>{list.length ? 'No matches. Try a shorter name.' : 'No hospitals available.'}</p>}</div></Card>
      <Card name="City areas" sub="Move the map to an area" icon="road"><div className="queue places">{NEAR.map(([n, p]) => <button key={n} className="inc" onClick={() => map.focus(p, 14.6)}><b>{n}</b></button>)}</div></Card>
    </Column>
    <Column side="right">
      <Card name="Route alternatives" sub={busy ? 'Calculating' : view ? `${view.ways.length === 1 ? 'One route' : `${view.ways.length} routes, quickest first`}` : 'Not available'} icon="route" fixed>
        {shown && view && <div className="hero"><strong>{minutes(shown.seconds)}</strong><span className="clockin">Arrives about {time(new Date(Math.max(view.at, Date.now()) + shown.seconds * 1000).toISOString())}</span><span className="soft">{km(shown.metres)}, {via(shown).replace('Via', 'via')}. Estimate{range(shown) ? `, ${range(shown)}` : ''}</span></div>}
        <div className="basis">{(shown || !busy) && <span className="tag">{!shown ? 'No estimate' : error ? 'Last estimate · update failed' : live ? 'Traffic-aware ETA' : 'Live traffic unavailable'}</span>}{stamp && <span className="soft small">{live ? `Calculated at ${stamp}` : `Assumed speeds, ${stamp}`}</span>}
          <Tip about="how the times are calculated">{live ? `${NAME[source]} estimates the travel time for ordinary cars and says that it takes traffic into account. It does not publish when it observed that traffic.` : 'The RAAHI route engine uses OpenStreetMap roads and an assumed speed for each kind of road. No live traffic is counted, so the real time can be much longer.'} No route is checked for ambulances. {live && 'These routes stay on this map and are not stored.'}</Tip></div>
        {kind === 'osm' && other && <button className="plain" onClick={() => choose(other)}><Icon name="feed" />See live traffic on {MAP_NAME[other]}</button>}
        {shown?.steps && <Directions key={`${view?.key}${shown.id}`} steps={shown.steps} metres={shown.metres} line={shown.line} onShow={p => map.focus(p, 17)} />}
        {error && <p className="err" role="alert">{error}</p>}
        {live && old && !busy && <p className="note" role="status">Calculated at {stamp}. Traffic may have changed.</p>}
        {view?.advice.filter(a => a.kind !== 'no_traffic').map((a, n) => <div key={n} className={`note ${a.kind}`} data-advice={a.kind}>{a.text}{a.kind === 'faster' && a.route !== undefined && a.route !== shown?.id && <button className="plain" onClick={() => setWay(a.route!)}>Show it</button>}</div>)}
        {live && !busy && (error || view && !view.ok) && <button className="plain" onClick={() => setOwn(true)}>Preview with assumed speeds</button>}{own && <button className="plain" onClick={() => setOwn(false)}>Ask {MAP_NAME[kind]} again, with traffic</button>}
        <div className="queue">{view && ordered.map(w => <button key={w.id} className="inc way" aria-pressed={w === shown} onClick={() => setWay(w.id)}>
          <span className="inrow"><b className="mins">{minutes(w.seconds)}</b><b className="far">{km(w.metres)}</b></span>
          {range(w) && <span className="range">Range {range(w)}</span>}
          {(w === fastest && many || w.shortest && many || w.blocked_by.length > 0 || doubts(w).length > 0 || w.incidents.length > 0) && <span className="tags">{w === fastest && many && <span className="tag good">Fastest estimated route</span>}{doubts(w).length > 0 && !w.blocked_by.length && <span className="tag urgent">Uncertain: report on it</span>}{w.shortest && many && <span className="tag">Shortest distance</span>}{w.blocked_by.length > 0 && <span className="tag critical">{w.blocked_sure ? 'Blocked: closed road on it' : 'Closed road on or beside it'}</span>}{w.incidents.length > 0 && <span className="tag urgent">{w.incidents.length} incident{w.incidents.length > 1 && 's'}, {NAME[source]}</span>}</span>}
          <span className="soft small">{via(w)}</span>
          <span className={w.delay !== null && w.delay > 60 || w.gates ? 'due small' : 'soft small'}>{[w.delay !== null && delayWords(w.delay, view.calmKind), w.gates > 0 && `${w.gates} gate${w.gates > 1 ? 's' : ''} not confirmed open`].filter(Boolean).join(' · ')}</span></button>)}{busy && !view && <p role="status">Calculating routes</p>}</div>
        <button className="plain" disabled={busy} onClick={() => void again()}>{error ? 'Try again' : 'Refresh route'}</button>
        {shown && view && <details><summary>Selected route details</summary>{live && <Detail w={shown} name={NAME[source]} />}<Facts rows={[['Estimated duration', `${minutes(shown.seconds)}${range(shown) ? `, range ${range(shown)}` : ''}`], ['Distance', km(shown.metres)], [view.calmKind.startsWith('without') ? 'Without traffic' : 'Usual duration', shown.calm !== null && `${minutes(shown.calm)}${view.calmKind.startsWith('without') ? '' : ', from past traffic'}`], ['Traffic delay', live && (shown.delay === null ? 'Not known' : delayWords(shown.delay, view.calmKind).replace('Traffic delay ', ''))],
          ['Traffic observed', live && `Time not published by ${NAME[source]}`], ['Known incidents', [...shown.blocked_by.map(r => `${r}: closed`), ...doubts(shown), ...shown.incidents.map(i => i.description || i.category)].join('. ') || 'None reported. The road may still be blocked'], ['Provider', view.name], ['Access', 'Entrances not verified. The route ends near the hospital']]} /></details>}</Card>
      {!HAS_TRAFFIC[kind] && config && !config.off.mappls && <Mappls key={`${from}${to}`} from={from} to={to} />}
      {place && <section className="card review" aria-label="Hospital"><h2>{place.name}</h2><Facts rows={[['Record', place.hospital_id], ['Address', place.address], ['Phone', place.contact_phone ?? 'Not known'], ['Emergency', place.emergency_phone ?? 'Not known'], ['Service', place.published_service], ['Beds', place.bed_availability === 'unknown' ? 'Not known' : place.bed_availability], ['Reviewed', place.reviewed_on ?? 'Not yet']]} />
        <h3>Ambulance access</h3><dl className="facts">{Object.entries(place.access).map(([k, a]) => <div key={k} style={{ display: 'contents' }}><dt>{ACCESS[k] ?? k.replaceAll('_', ' ')}</dt><dd className={a?.status === 'verified' ? 'okay' : ''}>{a?.status === 'verified' ? `Checked${a.verified_on ? ` on ${a.verified_on}` : ''}` : a?.status === 'rejected' ? 'Checked, not usable' : 'Not verified'}</dd></div>)}</dl>
        <p className="soft small">Zoom in to see possible gates from map data. None is confirmed.</p>
        <div className="two"><button className="plain" onClick={() => setFrom(place.hospital_id)}>From here</button><button className="plain" onClick={() => setTo(place.hospital_id)}>To here</button></div>
        {role === 'operator' && <EntranceCheck key={place.hospital_id} place={place} features={gates.data} spot={spot} onSaved={() => void places.again()} />}<button className="link" onClick={() => { setOpen(''); setSpot(null); }}>Close</button></section>}
      {HAS_TRAFFIC[kind] && <Card name="Traffic on the map" sub={`Live from ${MAP_NAME[kind]}`} icon="feed"><Legend />{kind === 'mapbox' && layers.traffic && <Share at={traffic.at} state={traffic.state} />}</Card>}
    </Column><Zoom /></Cols></>;
}

const delayWords = (s: number, calm: string) => { const base = calm.startsWith('without') ? 'without traffic' : 'usual'; return s > 60 ? `Traffic delay +${minutes(s)}` : s < -60 ? `${minutes(-s)} faster than ${base}` : 'Traffic delay under 1 min'; };
/** How much of the route has congestion detail. A provider without it is not a provider without traffic: the two are never put together. */
function Detail({ w, name }: { w: Way; name: string }) {
  const c = w.coverage, little = c !== null && c.unknown_pct > 30;
  return <div className="basis" data-coverage={c ? c.known_pct : 'unknown'}><span className={`tag wrap ${little ? 'urgent' : ''}`}>{c ? `Congestion detail: ${c.known_pct}% of route` : 'Congestion detail: Coverage unknown'}</span>
    <Tip about="congestion detail">{c ? `${name} publishes congestion for ${c.known_pct}% of the length of this route and none for the other ${c.unknown_pct}%${w.jam_share ? `; ${Math.round(w.jam_share * 100)}% is heavy` : ''}. Roads without it may be clear or busy.` : `${name} does not say for how much of the route it has congestion information.`} This is not the share of the travel time that counts traffic, and it is not the share of coloured roads on the map.</Tip></div>;
}
function Reports({ data, error, at, chosen, mapbox, role, onPick }: { data: StatusReport[]; error: string; at?: string; chosen: string; mapbox: boolean; role: string; onPick(r: StatusReport): void }) {
  const near = [...data].sort((a, b) => Number(b.road_state === 'closed') - Number(a.road_state === 'closed') || a.age_s - b.age_s);
  return <Card name="Road reports" sub={!at ? (error ? 'Not available' : 'Loading') : error ? `Old list, from ${time(at)}` : !data.length ? 'None made in RAAHI' : `${data.filter(r => r.status !== 'reopened' && !(r.status === 'verified' && r.road_state === 'clear')).length} active`} icon="bell">
    {error && <p className="err" role="alert">{error}{at && ' This list may be old.'}</p>}
    <div className="queue">{near.map(r => { const [words, tone] = standing(r); return <button key={r.id} className="inc" aria-pressed={r.id === chosen} onClick={() => onPick(r)}><b>{r.road}</b><span className={`tag wrap ${tone}`}>{words}</span><span className="soft">{KINDS[r.type] ?? 'Road problem'}, {r.direction === 'unknown' ? 'direction not known' : r.direction === 'both' ? 'both directions' : `towards ${r.direction}`}, {ago(r.age_s)}</span></button>; })}</div>
    {at && !data.length && !error && <p>No reports. Roads may still be blocked.</p>}
    <p className="soft small">From RAAHI users only, not from the whole city.{mapbox && ' Mapbox names incidents only along a requested route.'} {(role === 'operator' || role === 'authority') && <a href="#/roads">Review reports</a>}</p></Card>;
}
/** How much of the main roads in view has a colour, by length. A share is given only where it can be measured. */
function Share({ at, state }: { at: number; state: string }) {
  const { map } = useMap(), [big, setBig] = useState<LngLat[][]>([]), [c, setC] = useState<Coverage | null>(null);
  useEffect(() => { roads().then(g => setBig(g.features.filter(f => BIG.has(String(f.properties.kind))).flatMap(f => (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) as LngLat[][]))).catch(() => {}); }, []);
  useEffect(() => setC(state === 'shown' || state === 'nothing' ? map.coverage(big) : null), [at, state, big, map]);
  if (!c || c.km < 0.5) return <p className="soft small" data-share="">Map colour coverage: zoom in to measure it.</p>;
  const share = Math.round((c.knownKm / c.km) * 100);
  return <div data-share={share} data-km={c.km.toFixed(2)}><div className="track big"><i style={{ width: `${share}%` }} /></div><p className="small"><b>Map colour coverage: {share}%</b> ({c.knownKm.toFixed(1)} of {c.km.toFixed(1)} km of main road in view, in at least one direction). It says nothing about the route times.</p></div>;
}
/** Mappls' numbers, only when somebody asks, because each question counts against its free allowance. */
function Mappls({ from, to }: { from: string; to: string }) {
  const [t, setT] = useState<MapplsTimes | null>(null), { busy, error, run } = useRun();
  return <Card name="Mappls travel time" sub="Numbers only, on request" icon="feed"><button className="plain" disabled={busy} onClick={() => void run(async () => setT(await server.mappls(from, to)))}>{busy ? 'Asking Mappls' : 'Get the traffic delay from Mappls'}</button>{error && <p className="err" role="alert">{error}</p>}
    {t && <><Facts rows={[['Without traffic', t.calm ? `${minutes(t.calm.seconds)}, ${km(t.calm.metres)}` : `Not given: ${t.calm_why || t.calm_state}`], ['With traffic now', t.traffic ? `${minutes(t.traffic.seconds)}, ${km(t.traffic.metres)}` : `Not given: ${t.traffic_why || t.traffic_state}`], ['Traffic adds', t.comparable && t.delay_s !== null ? (t.delay_s < 30 ? 'Nothing to speak of' : minutes(t.delay_s)) : 'Cannot be said'], ['Calculated at', time(t.asked_at)]]} />{t.note && <p className="small">{t.note}</p>}<p className="soft small">Mappls adds traffic to its usual route. It does not search for a route with less traffic, and its route may differ from those above.</p></>}</Card>;
}
