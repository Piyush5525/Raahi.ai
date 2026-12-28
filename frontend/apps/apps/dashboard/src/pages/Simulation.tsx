import { errorText, type HospitalPlace, lineLength, pointAt, toLine, type Advice, type Incident, type LngLat, type SimEvent, type SimKind, type SimLeg, type SimPlan, type SimSegment } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Icon } from '../components/icons';
import { Card, Cols, Column, Facts, km, minutes, usePoll, Zoom } from '../components/ui';
import { server } from '../config';
import type { Spot } from '../model/engine';

interface Ends { from: string; to: string; setFrom(id: string): void; setTo(id: string): void; list: HospitalPlace[] }
const spots = (e: Ends): Spot[] => e.list.map(h => ({ id: h.hospital_id, name: h.name, at: [h.campus.lon, h.campus.lat], tone: h.hospital_id === e.from ? 'from' : h.hospital_id === e.to ? 'to' : 'plain' }));
function EndsForm({ e, disabled }: { e: Ends; disabled?: boolean }) {
  const pick = (label: string, v: string, set: (id: string) => void) => <label>{label}<select value={v} disabled={disabled} onChange={x => set(x.target.value)}>{e.list.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>;
  return <div className="ends">{pick('From (A)', e.from, e.setFrom)}{pick('To (B)', e.to, e.setTo)}<button className="plain" disabled={disabled} onClick={() => e.setFrom(e.to)}>Swap A and B</button></div>;
}
/** Only on a development server (`api_run.py --demo`), at #/simulation. The normal app has no way to it, and its server refuses the addresses. */
export function SimulationPage() {
  const [from, setFrom] = useState('H001'), [to, setTo] = useState('H002'), places = usePoll(() => server.hospitals(), 300000, []);
  const ends = useMemo<Ends>(() => ({ from, to, setFrom: id => { if (id === to) setTo(from); setFrom(id); }, setTo: id => { if (id === from) setFrom(to); setTo(id); }, list: places.data ?? [] }), [from, to, places.data]);
  return places.data ? <Simulation key={`${from}${to}`} ends={ends} tabs={null} /> : null;
}

const KIND: Record<SimKind, string> = { congestion: 'Heavy traffic', accident: 'Small accident, road open', unverified: 'Unverified accident', works: 'Road works', closed: 'Road closed' };
const LOOK = { congestion: 'partial', works: 'partial', accident: 'partial', unverified: 'uncertain', closed: 'closed' } as const;
const FAST = [1, 5, 20, 60];
/** Where the vehicle is after t seconds on these pieces of road. */
function along(legs: SimLeg[], t: number) {
  let left = t;
  for (let n = 0; n < legs.length; n++) { const l = legs[n]; if (left < l.seconds || n === legs.length - 1) return { n, offset: l.from + (l.metres - l.from) * (l.seconds ? Math.min(1, left / l.seconds) : 1) }; left -= l.seconds; }
  return { n: 0, offset: 0 };
}
const spotOf = (legs: SimLeg[], t: number): LngLat => { const { n, offset } = along(legs, t), line = toLine(legs[n].coords); return line.length > 1 ? pointAt(line, lineLength(line) * (legs[n].metres ? offset / legs[n].metres : 0)) : line[0]; };
const total = (legs: SimLeg[]) => legs.reduce((s, l) => s + l.seconds, 0);
const joined = (legs: SimLeg[]) => legs.flatMap((l, n) => toLine(l.coords).slice(n ? 1 : 0));

/** A made-up drive on the real road map. The server only answers route questions here: nothing is saved, and nobody is told. */
function Simulation({ ends, tabs }: { ends: Ends; tabs: ReactNode }) {
  const { map } = useMap();
  // the drive: the road pieces ahead, the seconds driven on them, and the pieces behind
  const [legs, setLegs] = useState<SimLeg[]>([]), [t, setT] = useState(0), [stopAt, setStopAt] = useState(Infinity), behind = useRef<number[]>([]), [started, setStarted] = useState(false);
  const [plan, setPlan] = useState<SimPlan | null>(null), [events, setEvents] = useState<SimEvent[]>([]), [running, setRunning] = useState(false), [speed, setSpeed] = useState(20), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [segments, setSegments] = useState<SimSegment[]>([]), [segment, setSegment] = useState(0), [lostAt, setLostAt] = useState<LngLat | null>(null), [feedDown, setFeedDown] = useState(false), [kept, setKept] = useState(false), [follow, setFollow] = useState(true), [log, setLog] = useState<string[]>([]);
  const next = useRef(1), round = useRef(0), now = useRef({ legs, t, started }); now.current = { legs, t, started };
  const say = (text: string) => setLog(l => (l[0] === text ? l : [text, ...l].slice(0, 6)));

  /** Asks for the best ways under these events. take: which of the new ways to drive; without it, a drive that has begun stays on its way. */
  const ask = useCallback(async (list: SimEvent[], down: boolean, take?: number) => {
    const mine = ++round.current, { legs: old, t: at, started: moving } = now.current; setBusy(true); setError('');
    try {
      const p = along(old, at), before = [...behind.current, ...old.slice(0, p.n).map(l => l.edge)].slice(-10);
      const r = await server.simulate({ origin: ends.from, destination: ends.to, events: down ? list.filter(e => e.kind !== 'congestion') : list, ...(moving && old.length ? { at: { edge: old[p.n].edge, offset: p.offset, before }, current: old.slice(p.n).map(l => l.edge) } : {}) });
      if (mine !== round.current) return;
      const chosen = moving && take === undefined ? r.present?.legs : r.routes[take ?? 0]?.legs ?? r.present?.legs, go = chosen ?? [], shut = new Set(r.events.filter(e => e.kind === 'closed').flatMap(e => e.edges));
      const wall = take === undefined && r.present && !r.present.passable ? go.findIndex(l => shut.has(l.edge)) : -1;
      if (moving) behind.current = before;
      setPlan(take === undefined ? r : { ...r, present: null, advice: r.advice.filter(a => !a.confirm) }); setLegs(go); setT(0); setStopAt(wall < 0 ? Infinity : total(go.slice(0, wall))); setKept(false);
      for (const a of r.advice.slice().reverse()) say(a.text);
      if (!moving && go.length) map.fit(joined(go));
    } catch (e) { if (mine === round.current) setError(errorText(e)); }
    finally { if (mine === round.current) setBusy(false); }
  }, [ends.from, ends.to, map]);
  useEffect(() => { void ask([], false); return () => { round.current++; }; }, [ask]);

  const all = useMemo(() => total(legs), [legs]), end = Math.min(all, stopAt);
  useEffect(() => { if (!running || busy || !legs.length) return; const i = setInterval(() => setT(x => Math.min(end, x + speed / 10)), 100); return () => clearInterval(i); }, [running, busy, speed, end, legs.length]);
  const arrived = legs.length > 0 && started && t >= all, held = started && !arrived && t >= stopAt;
  useEffect(() => { if (arrived) { setRunning(false); say('Arrived at the hospital.'); } else if (held) { setRunning(false); say('Stopped before the closed road.'); } }, [arrived, held]);

  const here = along(legs, t), car = legs.length ? spotOf(legs, t) : null, left = { s: all - t, m: legs.length ? legs.slice(here.n + 1).reduce((s, l) => s + l.metres, 0) + legs[here.n].metres - here.offset : 0 };
  const advice = plan?.advice.find(a => a.confirm), offer = advice && !kept ? plan?.routes[0] : null, chosen = segments[segment], hasClosed = events.some(e => e.kind === 'closed');
  const pins = useMemo<Incident[]>(() => (plan?.events ?? []).filter(e => e.kind !== 'congestion').map(e => { const path = toLine(e.lines[0]); return { id: `sim-${e.id}`, category: 'crash', edgeId: '', road: `Simulated: ${KIND[e.kind]}, ${e.road}`, junction: '', direction: e.direction, towards: '', from: path[0], to: path[path.length - 1], path, status: LOOK[e.kind], needsReview: false, delayMinutes: 0, blockedLanes: [], vehicleClass: 'all', version: 1, cctv: 'none', evidence: [], decisions: [] }; }), [plan]);
  const place = useCallback((p: LngLat) => { server.simRoad(p[1], p[0]).then(s => { setSegments(s); const mine = s.findIndex(x => now.current.legs.some(l => l.edge === x.edge)); setSegment(Math.max(0, mine)); setError(''); }).catch(e => { setSegments([]); setError(errorText(e)); }); }, []);
  const lines = useMemo(() => [{ id: 'way', line: joined(legs), tone: 'main' as const }, ...(offer ? [{ id: 'offer', line: toLine(offer.coords), tone: 'other' as const }] : started ? [] : (plan?.routes.slice(1) ?? []).map(r => ({ id: `way${r.id}`, line: toLine(r.coords), tone: 'other' as const }))), ...(plan?.events ?? []).filter(e => e.kind === 'closed' || e.kind === 'works' || e.kind === 'congestion').flatMap(e => e.lines.map((l, n) => ({ id: `ev${e.id}-${n}`, line: toLine(l), tone: e.kind === 'closed' ? 'closed' as const : 'slow' as const }))), ...(chosen ? [{ id: 'picked', line: toLine(chosen.coords), tone: 'mark' as const }] : [])], [legs, offer, plan, chosen, started]);
  const marks = useMemo(() => spots(ends), [ends]);
  useScene(useMemo(() => ({ hospitals: marks, lines, incidents: pins, car: car && { at: lostAt ?? car, lost: !!lostAt }, follow: follow && running, onPlace: place }), [marks, lines, pins, car?.[0], car?.[1], lostAt, follow, running, place]));

  /** The road piece for a new event: the one picked on the map, else one nearly half-way ahead on the route. */
  const target = () => { if (chosen) return chosen.edge; const goal = t + (all - t) * 0.45; let s = 0, best = -1; for (let n = 0; n < legs.length; n++) { s += legs[n].seconds; if (n > here.n && (s >= goal || best < 0)) { best = n; if (s >= goal && legs[n].road && legs[n].metres > 40) break; } } return best < 0 ? undefined : legs[best].edge; };
  const add = (kind: SimKind) => { const edge = target(); if (edge === undefined) return setError('Too close to the hospital. Reset first.'); const list = [...events, { id: next.current++, kind, edge }]; setEvents(list); setSegments([]); void ask(list, feedDown); };
  const change = (list: SimEvent[], text: string) => { setEvents(list); say(text); void ask(list, feedDown); };
  const go = () => { if (arrived) return; setStarted(true); setRunning(true); if (!started) say('The simulated ambulance has left.'); };
  const reset = () => { setRunning(false); setStarted(false); behind.current = []; now.current = { legs: [], t: 0, started: false }; setLegs([]); setT(0); setEvents([]); setSegments([]); setLostAt(null); setFeedDown(false); setLog([]); void ask([], false); };
  const gps = () => { if (lostAt) { setLostAt(null); say('The position is back.'); } else { setLostAt(car); say('Position lost. The last known place is shown.'); } };
  const feed = () => { setFeedDown(!feedDown); say(feedDown ? 'The traffic feed is back.' : 'Traffic feed lost. Slow roads can no longer be seen.'); void ask(events, !feedDown); };
  const status = !legs.length ? (busy ? 'Planning' : 'No way') : arrived ? 'Arrived' : held ? 'Stopped' : lostAt ? 'Position lost' : running ? 'Driving' : started ? 'Paused' : 'Ready';
  return <Cols title="Simulation" data-mode="simulation" data-status={status}>
    <p className="simbadge" role="note">SIMULATION. Nothing here is real.</p>
    <Column side="left"><Card name="Simulation" sub="A made-up drive" icon="route" fixed>{tabs}<EndsForm e={ends} disabled={started} /></Card>
      <Card name="Try a situation" sub={chosen ? `On ${chosen.road}` : 'On the road ahead, or click a road'} icon="road" fixed>
        {segments.length > 1 && <fieldset><legend>Direction</legend><div className="pick">{segments.map((s, n) => <button key={s.edge} aria-pressed={n === segment} onClick={() => setSegment(n)}>{s.direction}</button>)}</div></fieldset>}
        {chosen && <button className="link" onClick={() => setSegments([])}>Use the road ahead instead</button>}
        <div className="pick stack"><button disabled={busy || !events.length} onClick={() => change([], 'Normal driving again.')}>Normal driving</button>{(Object.keys(KIND) as SimKind[]).map(k => <button key={k} disabled={busy || arrived || !legs.length} onClick={() => add(k)}>{KIND[k]}</button>)}
          <button disabled={busy || !hasClosed} onClick={() => change(events.filter(e => e.kind !== 'closed'), 'The road is open again.')}>Road opens again</button><button disabled={busy || arrived || (plan?.routes.length ?? 0) < 2} onClick={() => { say('Another way was chosen.'); void ask(events, feedDown, 1); }}>Take another way</button>
          <button aria-pressed={!!lostAt} disabled={!car} onClick={gps}>GPS lost</button><button aria-pressed={feedDown} disabled={busy} onClick={feed}>Traffic feed down</button></div>
        {events.length > 0 && <ul className="docs">{(plan?.events ?? []).map(e => <li key={e.id}><span><b>{KIND[e.kind]}</b><small>{e.road}, {e.direction}</small></span><button className="plain" disabled={busy} aria-label={`Remove ${KIND[e.kind]}`} onClick={() => change(events.filter(x => x.id !== e.id), `Removed: ${KIND[e.kind].toLowerCase()}.`)}>Remove</button></li>)}</ul>}</Card></Column>
    <Column side="right"><section className="card review" aria-label="Simulated drive">
      <div className="eta"><div><strong>{lostAt ? '--' : legs.length ? (arrived ? 'Here' : minutes(left.s)) : '--'}</strong><span className="soft">{lostAt ? 'Not known until the position is back' : arrived ? 'At the hospital' : legs.length ? `${km(left.m)} left${legs[here.n].road ? `, on ${legs[here.n].road}` : ''}` : status}</span></div><span className="tag sim" role="status">{status}</span></div>
      {error && <p className="err" role="alert">{error}</p>}{!legs.length && !busy && error && <button className="plain" onClick={reset}>Try again</button>}
      {feedDown && <p className="note">No traffic information. The roads may be busy, and the time may be too short.</p>}
      {plan?.advice.filter(a => a !== advice).map(a => <Tip key={a.kind} a={a} />)}
      {advice && !kept && offer && <fieldset className="offer"><Tip a={advice} /><Facts rows={[['New way', `${minutes(offer.eta_s)}, ${km(offer.metres)}`], ['By', offer.by.join(', ')], ['Present way', plan?.present?.passable && plan.present.eta_s !== null ? `${minutes(plan.present.eta_s)}, ${km(plan.present.metres)}` : 'Closed ahead']]} /><div className="two"><button className="plain" onClick={() => { setKept(true); say('The driver kept the present way.'); }}>Keep</button><button className="main" disabled={busy} onClick={() => { say('The driver took the new way.'); void ask(events, feedDown, 0); }}>Take the new way</button></div></fieldset>}
      <div className="two"><button className="main" disabled={busy && !running || arrived || held || !legs.length} onClick={() => (running ? setRunning(false) : go())}><span className="roll"><Icon name={running ? 'pause' : 'play'} />{running ? 'Pause' : started ? 'Continue' : 'Start'}</span></button><button className="plain" onClick={reset}>Reset</button></div>
      <fieldset><legend>Speed of time</legend><div className="pick four">{FAST.map(f => <button key={f} aria-pressed={speed === f} onClick={() => setSpeed(f)}>{f}×</button>)}</div></fieldset>
      <label className="tick"><input type="checkbox" checked={follow} onChange={e => setFollow(e.target.checked)} />Follow the ambulance</label></section>
      <Card name="What happened" sub="Newest first" icon="log" fixed><ul className="docs">{log.map((l, n) => <li key={`${log.length - n}${l}`}><span>{l}</span></li>)}</ul>{!log.length && <p>Press Start, then try a situation.</p>}<p className="soft small">Assumed speeds by kind of road. Not legal limits, and not checked for ambulances.</p></Card></Column><Zoom /></Cols>;
}
const Tip = ({ a }: { a: Advice }) => <p className={`note ${a.kind}`}>{a.text}</p>;
