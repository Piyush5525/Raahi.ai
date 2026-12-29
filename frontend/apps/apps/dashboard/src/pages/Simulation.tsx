import { bearing, errorText, type HospitalPlace, lineLength, pointAt, toLine, type LngLat, type SimEvent, type SimKind, type SimLeg, type SimLevel, type SimPlan, type SimSegment } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { TurnBanner } from '../components/Directions';
import { Icon } from '../components/icons';
import { MapKey } from '../components/MapMenu';
import { Card, Cols, Column, km, minutes, usePoll, Zoom } from '../components/ui';
import { server } from '../config';
import type { AheadLevel, AheadPart } from '../model/ahead';
import { TrafficKey } from '../components/TrafficKey';
import { TRAFFIC_COLOR, type Line, type Mark, type Spot } from '../model/engine';

/** Only on the simulator, a server of its own that keeps no records and cannot write to the records of RAAHI. */
export function SimulationPage() {
  const [ends, setEnds] = useState<[string, string]>(['H001', 'H002']), places = usePoll(() => server.hospitals(), 300000, []), [from, to] = ends;
  const pick = (a: string, b: string) => setEnds(a === b ? [to, from] : [a, b]);
  return places.data ? <Simulation key={`${from}${to}`} from={from} to={to} pick={pick} list={places.data} /> : <Cols title="Simulation"><Column side="left"><Card name="Simulation" icon="flask" fixed>{places.error ? <><p className="err" role="alert">{places.error}</p><button className="plain" onClick={() => void places.again()}>Try again</button></> : <p role="status">Loading the hospitals</p>}</Card></Column></Cols>;
}

const LEVEL: Record<SimLevel, string> = { free: 'Free flow', moderate: 'Moderate', heavy: 'Heavy', severe: 'Severe' }, COLOUR: Record<SimLevel, string> = { free: TRAFFIC_COLOR.low, moderate: TRAFFIC_COLOR.moderate, heavy: TRAFFIC_COLOR.heavy, severe: TRAFFIC_COLOR.severe };
const KIND: Record<SimKind, string> = { congestion: 'Traffic', unverified: 'Unverified report', accident: 'Accident, road open', accident_closed: 'Accident, road closed', partial: 'Partly blocked', works: 'Construction', closed: 'Road closed' };
const SHUT = new Set<SimKind>(['closed', 'accident_closed']), FAST = [1, 2, 5, 10], LASTS: [string, number][] = [['Until I end it', 0], ['2 min', 120], ['5 min', 300], ['15 min', 900]], REACH: [string, number][] = [['Short, 150 m', 150], ['400 m', 400], ['1 km', 1000], ['2 km', 2000]];
/** The colour of the way ahead: green, yellow and red as in the key. */
const AHEAD: Record<SimLevel, AheadLevel> = { free: 'clear', moderate: 'slow', heavy: 'heavy', severe: 'heavy' };
const LOOK: Record<SimKind, Mark['status']> = { congestion: 'partial', works: 'partial', accident: 'partial', partial: 'partial', unverified: 'uncertain', closed: 'closed', accident_closed: 'closed' };
const WAY: Record<string, string> = { N: 'North', NE: 'North-east', E: 'East', SE: 'South-east', S: 'South', SW: 'South-west', W: 'West', NW: 'North-west' }, toward = (d: string) => WAY[d] ?? d, roadName = (r: string) => r.replace(/^./, c => c.toUpperCase());
const nameOf = (e: { kind: SimKind; level?: SimLevel | null }) => (e.kind === 'congestion' ? `${LEVEL[e.level ?? 'heavy']}${e.level === 'free' ? '' : ' traffic'}` : KIND[e.kind]);
interface Live extends SimEvent { until: number | null }
interface Note { n: number; at: number; text: string; tone: '' | 'warn' | 'bad' | 'good' }

/** Where the vehicle is after t seconds on these pieces of road. */
function along(legs: SimLeg[], t: number) {
  let left = t;
  for (let n = 0; n < legs.length; n++) { const l = legs[n]; if (left < l.seconds || n === legs.length - 1) return { n, offset: l.from + (l.metres - l.from) * (l.seconds ? Math.min(1, left / l.seconds) : 1) }; left -= l.seconds; }
  return { n: 0, offset: 0 };
}
const spotOf = (legs: SimLeg[], t: number): LngLat => { const { n, offset } = along(legs, t), line = toLine(legs[n].coords); return line.length > 1 ? pointAt(line, lineLength(line) * (legs[n].metres ? offset / legs[n].metres : 0)) : line[0]; };
/** The road behind the vehicle, up to where it is. */
function driven(legs: SimLeg[], t: number): LngLat[] {
  if (!legs.length) return []; const { n, offset } = along(legs, t), out = legs.slice(0, n).flatMap(l => toLine(l.coords)), line = toLine(legs[n].coords), whole = lineLength(line) * (legs[n].metres ? offset / legs[n].metres : 0); let run = 0;
  for (let i = 0; i < line.length; i++) { if (i) run += lineLength([line[i - 1], line[i]]); if (run > whole) break; out.push(line[i]); } out.push(spotOf(legs, t)); return out;
}
const total = (legs: SimLeg[]) => legs.reduce((s, l) => s + l.seconds, 0), joined = (legs: SimLeg[]) => legs.flatMap((l, n) => toLine(l.coords).slice(n ? 1 : 0));
const signed = (s: number) => (Math.abs(s) < 30 ? 'same time' : s > 0 ? `${minutes(s)} longer` : `${minutes(-s)} shorter`);

/** A made-up drive on the real road map. The server only answers questions about ways: nothing is saved, and nobody is told. */
function Simulation({ from, to, pick, list }: { from: string; to: string; pick(a: string, b: string): void; list: HospitalPlace[] }) {
  const { map } = useMap();
  // the drive: the road pieces ahead, the seconds driven on them, the pieces behind, and the simulated clock
  const [legs, setLegs] = useState<SimLeg[]>([]), [t, setT] = useState(0), [clock, setClock] = useState(0), [stopAt, setStopAt] = useState(Infinity), [started, setStarted] = useState(false), [running, setRunning] = useState(false), [speed, setSpeed] = useState(5), behind = useRef<number[]>([]), [trail, setTrail] = useState<LngLat[]>([]), born = useRef(Date.now()), changed = useRef<number | null>(null);
  const [plan, setPlan] = useState<SimPlan | null>(null), [chosen, setChosen] = useState(0), [events, setEvents] = useState<Live[]>([]), [busy, setBusy] = useState(false), [error, setError] = useState(''), [kept, setKept] = useState(false), [notes, setNotes] = useState<Note[]>([]);
  const [segments, setSegments] = useState<SimSegment[]>([]), [segment, setSegment] = useState(0), [both, setBoth] = useState(false), [reach, setReach] = useState(400), [lasts, setLasts] = useState(0), [lostAt, setLostAt] = useState<LngLat | null>(null), [feedDown, setFeedDown] = useState(false), [follow, setFollow] = useState(false);
  const [peek, setPeek] = useState(false);
  useEffect(() => { if (!peek) return; const timer = setTimeout(() => setPeek(false), 6000); return () => clearTimeout(timer); }, [peek]);
  const next = useRef(1), round = useRef(0), asked = useRef(0), now = useRef({ legs, t, clock, started, events, feedDown }); now.current = { ...now.current, legs, t, clock, started, events, feedDown };
  const say = useCallback((text: string, tone: Note['tone'] = '') => setNotes(l => (l[0]?.text === text ? l : [{ n: (l[0]?.n ?? 0) + 1, at: now.current.clock, text, tone }, ...l].slice(0, 30))), []);

  /** Asks for the best ways under these events. take: the way to change to; without it, a drive that has begun stays on its way. */
  const ask = useCallback(async (all: Live[], down: boolean, take?: SimLeg[], quiet = false) => {
    const mine = ++round.current, { legs: old, t: at, started: moving, clock: time } = now.current; setBusy(true); setError(''); asked.current = time;
    try {
      const p = along(old, at), before = [...behind.current, ...old.slice(0, p.n).map(l => l.edge)].slice(-10);
      const r = await server.simulate({ origin: from, destination: to, events: (down ? all.filter(e => e.kind !== 'congestion') : all).map(({ until: _, ...e }) => e), ...(changed.current === null ? {} : { since_change_s: Math.round(time - changed.current) }), ...(moving && old.length ? { at: { edge: old[p.n].edge, offset: p.offset, before }, current: old.slice(p.n).map(l => l.edge) } : {}) });
      if (mine !== round.current) return;
      const same = (legs: SimLeg[]) => { const set = new Set(take?.map(l => l.edge)); return legs.reduce((s, l) => s + (set.has(l.edge) ? l.metres : 0), 0) / Math.max(1, legs.reduce((s, l) => s + l.metres, 0)); }, best = take ? r.routes.map((w, n) => [same(w.legs), n]).sort((a, b) => b[0] - a[0])[0]?.[1] ?? 0 : 0;
      const go = (moving && !take ? r.present?.legs : r.routes[best]?.legs) ?? [], shut = new Set(r.events.filter(e => SHUT.has(e.kind)).flatMap(e => e.edges));
      const wall = !take && r.present && !r.present.passable ? go.findIndex(l => shut.has(l.edge)) : -1;
      if (moving && old.length) { behind.current = before; setTrail(x => [...x, ...driven(old, at)]); }
      if (take) changed.current = time;
      setPlan(take && moving ? { ...r, present: null, decision: null, advice: r.advice.filter(a => !a.confirm) } : r); setChosen(best); setLegs(go); setT(0); setStopAt(wall < 0 ? Infinity : total(go.slice(0, wall))); setKept(k => quiet && k);
      if (!quiet) { if (r.decision && !take) say(r.decision.text, r.decision.choice === 'must' || r.decision.choice === 'none' ? 'bad' : r.decision.choice === 'offer' ? 'warn' : ''); else if (!take) for (const a of r.advice.slice().reverse()) say(a.text, 'warn'); }
      // after a change: the vehicle, what has happened and the ways for a moment, then behind the vehicle again
      if (moving && !quiet && !take && r.events.length && old.length) { const all = [spotOf(old, at), ...r.events.flatMap(e => toLine(e.lines[0] ?? [])), ...(r.decision?.choice === 'offer' || r.decision?.choice === 'must' ? toLine(r.routes[0]?.coords ?? []) : [])]; setPeek(true); setTimeout(() => { if (mine === round.current) map.fit(all); }, 60); /* the bar with the next turn is gone by then */ } else if (take) setPeek(false);
      if (!moving && go.length) map.fit([...list.filter(h => h.hospital_id === from || h.hospital_id === to).map(h => [h.campus.lon, h.campus.lat] as LngLat), ...r.routes.flatMap(w => toLine(w.coords))]);
    } catch (e) { if (mine === round.current) setError(errorText(e)); }
    finally { if (mine === round.current) setBusy(false); }
  }, [from, to, list, map, say]);
  useEffect(() => { void ask([], false); return () => { round.current++; }; }, [ask]);

  const all = useMemo(() => total(legs), [legs]), end = Math.min(all, stopAt), arrived = legs.length > 0 && started && t >= all - 0.05, held = started && !arrived && t >= stopAt - 0.05;
  // the clock: as many simulated seconds as have passed for real, times the speed. It waits while a new way is being worked out
  useEffect(() => { if (!running || busy || !legs.length) return; let frame = 0, last = performance.now(); const go = (n: number) => { if (n - last >= 48) { const d = Math.min(0.5, (n - last) / 1000) * speed; last = n; setT(x => Math.min(end, x + d)); setClock(c => c + d); } frame = requestAnimationFrame(go); }; frame = requestAnimationFrame(go); return () => cancelAnimationFrame(frame); }, [running, busy, speed, end, legs.length]);
  useEffect(() => { if (arrived) { setRunning(false); say('Arrived at the hospital.', 'good'); } else if (held) { setRunning(false); say('Stopped before the closed road.', 'bad'); } }, [arrived, held, say]);
  // an event ends when its time is over; while something slows the road, the ways are compared again every simulated minute
  useEffect(() => {
    if (busy) return; const over = events.filter(e => e.until !== null && e.until <= clock);
    if (over.length) { const left = events.filter(e => !over.includes(e)); setEvents(left); say(`Ended: ${over.map(nameOf).join(', ').toLowerCase()}.`); void ask(left, feedDown); }
    else if (running && events.length && clock - asked.current > 60) void ask(events, feedDown, undefined, true);
  }, [clock, events, busy, running, feedDown, ask, say]);

  const here = along(legs, t), car = legs.length ? spotOf(legs, t) : null, left = { s: Math.max(0, all - t), m: legs.length ? legs.slice(here.n + 1).reduce((s, l) => s + l.metres, 0) + legs[here.n].metres - here.offset : 0 };
  const path = started ? plan?.present ?? plan?.routes[chosen] : plan?.routes[chosen], delay = path?.delay_s ?? 0, decision = plan?.decision ?? null, offered = !kept && decision && (decision.choice === 'offer' || decision.choice === 'must') ? plan?.routes[0] ?? null : null, road = segments[segment];
  // on a phone the decision can be above or below what is on the screen
  const told = useRef<HTMLDivElement>(null); useEffect(() => { if (innerWidth < 900 && events.length && decision) told.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }, [decision, events.length]);
  const marks = useMemo<Spot[]>(() => list.map(h => ({ id: h.hospital_id, name: h.name, at: [h.campus.lon, h.campus.lat], tone: h.hospital_id === from ? 'from' : h.hospital_id === to ? 'to' : 'plain' })), [list, from, to]);
  const pins = useMemo<Mark[]>(() => (plan?.events ?? []).filter(e => e.kind !== 'congestion').map(e => ({ id: `sim-${e.id}`, path: toLine(e.lines[0]), status: LOOK[e.kind], road: e.road, needsReview: false, text: KIND[e.kind], crash: e.kind === 'accident' || e.kind === 'accident_closed' })), [plan]);
  const others = useMemo(() => (plan?.routes ?? []).map((r, n) => ({ r, n })).filter(({ n }) => (started ? plan?.present || n !== chosen : n !== chosen)), [plan, started, chosen]);
  // simulated traffic on each piece of the way. When the feed is lost, nothing is known, and nothing is shown as clear
  const parts = useMemo<AheadPart[]>(() => {
    if (feedDown) return [];
    const level = new Map<number, AheadLevel>();
    for (const e of plan?.events ?? []) if (e.kind !== 'unverified') for (const edge of e.edges) if (level.get(edge) !== 'heavy') level.set(edge, e.kind === 'congestion' ? AHEAD[e.level ?? 'heavy'] : SHUT.has(e.kind) ? 'heavy' : 'slow');
    let km = 0;
    return legs.map(l => { const from = km; km += lineLength(toLine(l.coords)); return { fromKm: from, toKm: km, level: level.get(l.edge) ?? 'clear' }; });
  }, [legs, plan, feedDown]);
  const lines = useMemo<Line[]>(() => [...others.map(({ r, n }) => ({ id: `way${n}`, line: toLine(r.coords), tone: 'other' as const, tag: `${r === offered ? 'New way, ' : ''}${minutes(r.eta_s)}`, ...(r === offered ? { color: '#0a8fd6' } : {}) })), { id: 'now', line: joined(legs), tone: 'main' as const, traffic: parts },
    ...(plan?.events ?? []).flatMap(e => e.lines.map((l, n) => ({ id: `ev${e.id}-${n}`, line: toLine(l), ...(e.kind === 'congestion' ? { tone: 'road' as const, color: COLOUR[e.level ?? 'heavy'], jam: ({ free: undefined, moderate: 'moderate', heavy: 'heavy', severe: 'severe' } as const)[e.level ?? 'heavy'] } : { tone: SHUT.has(e.kind) ? 'closed' as const : 'slow' as const, ...(e.kind === 'unverified' ? { color: '#2f6bb0' } : {}) }) }))).filter(l => l.tone !== 'slow' || l.line.length > 1), ...(road ? segments.filter((_, n) => both || n === segment).map((s, n) => ({ id: `picked${n}`, line: toLine(s.coords), tone: 'mark' as const, color: '#7a2fc4' })) : [])], [others, offered, legs, parts, plan, road, segments, segment, both]);
  const place = useCallback((p: LngLat) => { server.simRoad(p[1], p[0]).then(s => { setSegments(s); setSegment(Math.max(0, s.findIndex(x => now.current.legs.some(l => l.edge === x.edge)))); setError(''); }).catch(e => { setSegments([]); setError(errorText(e)); }); }, []);
  const change = useCallback((n: number) => {
    const way = plan?.routes[n]; if (!way || busy) return;
    if (!started) { setChosen(n); setLegs(way.legs); setT(0); setStopAt(Infinity); return; }
    say(`Changed to the way via ${way.by.join(', ') || 'local roads'}.`, 'good'); void ask(events, feedDown, way.legs);
  }, [plan, busy, started, events, feedDown, ask, say]);
  const onLine = useCallback((id: string) => { if (id.startsWith('way') && !started) change(Number(id.slice(3))); }, [change, started]);
  // over the next seconds of the drive, so that the map turns gently
  const soon = legs.length ? spotOf(legs, Math.min(all, t + 2)) : null, ahead = car && soon && lineLength([car, soon]) > 0.002 ? bearing(car, soon) : undefined, lastHeading = useRef<number | undefined>(undefined); if (ahead !== undefined) lastHeading.current = ahead; const heading = lastHeading.current;
  const past = useMemo(() => (started && !lostAt ? [...trail, ...driven(legs, t)] : started ? trail : null), [started, trail, legs, Math.round(t * 4), lostAt]);
  useScene(useMemo(() => ({ hospitals: marks, lines, incidents: pins, behind: past, car: car && started ? { at: lostAt ?? car, lost: !!lostAt, heading, big: lostAt ? 'GPS lost' : minutes(left.s), small: lostAt ? 'Last known place' : `SIMULATED, ${km(left.m)}` } : null, follow: follow && started && !peek, onPlace: place, ...(started ? {} : { onLine }) }), [marks, lines, pins, past, car?.[0], car?.[1], heading, started, lostAt, follow, peek, place, onLine, minutes(left.s), km(left.m)]));

  /** The road piece for a new event: the one picked on the map, else one about 40% of the way ahead. */
  const target = () => { if (road) return road.edge; const goal = t + (all - t) * 0.4; let s = 0, best = -1; for (let n = 0; n < legs.length; n++) { s += legs[n].seconds; if (n > here.n && (s >= goal || best < 0)) { best = n; if (s >= goal && legs[n].road && legs[n].metres > 40) break; } } return best < 0 ? undefined : legs[best].edge; };
  const add = (kind: SimKind, level?: SimLevel, only = false) => {
    const edge = target(); if (edge === undefined) return setError('Too close to the hospital. Reset first.');
    const it: Live = { id: next.current++, kind, edge, ...(level ? { level } : {}), ...(both && !only ? { both: true } : {}), ...(kind === 'congestion' || kind === 'works' || kind === 'partial' ? { reach_m: reach } : {}), until: lasts ? clock + lasts : null }, rest = kind === 'congestion' ? events.filter(e => e.kind !== 'congestion' || e.edge !== edge) : events;
    if (rest.length >= 20) return setError('At most 20 events at a time. Remove one first.'); const all = [...rest, it]; setEvents(all); setSegments([]); say(`Simulated: ${nameOf(it).toLowerCase()}.`); void ask(all, feedDown);
  };
  const change2 = (all: Live[], text: string) => { setEvents(all); say(text); void ask(all, feedDown); };
  const go = () => { if (arrived) return; if (!started) { born.current = Date.now(); setStarted(true); say('The simulated ambulance has left.', 'good'); setFollow(true); } setRunning(true); };
  const reset = () => { setRunning(false); setStarted(false); behind.current = []; changed.current = null; now.current = { ...now.current, legs: [], t: 0, clock: 0, started: false }; setLegs([]); setT(0); setClock(0); setTrail([]); setEvents([]); setSegments([]); setLostAt(null); setFeedDown(false); setFollow(false); setNotes([]); setPlan(null); void ask([], false); };
  const gps = () => { if (lostAt) { setLostAt(null); say('GPS is back.', 'good'); } else { setLostAt(car); say('GPS lost. The last known place is shown.', 'bad'); } };
  const feed = () => { const down = !feedDown; setFeedDown(down); say(down ? 'Traffic feed lost. Slow roads are unknown now.' : 'The traffic feed is back.', down ? 'bad' : 'good'); void ask(events, down); };
  const shutHere = started && plan?.present?.passable === false;
  const shutNow = events.some(e => SHUT.has(e.kind)), status = !legs.length ? (busy ? 'Planning' : 'No way') : arrived ? 'Arrived' : held ? 'Stopped' : lostAt ? 'GPS lost' : running ? 'Driving' : started ? 'Paused' : 'Ready', at = (s: number) => new Date(born.current + s * 1000).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false }), stamp = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const legend = { other: others.length > 0, doubt: false, blocked: false, closed: shutNow, partial: events.some(e => e.kind === 'works' || e.kind === 'partial' || e.kind === 'accident'), report: events.some(e => e.kind === 'unverified') }, whole = clock + left.s || 1;
  const field = (label: string, v: string, set: (id: string) => void) => <label>{label}<select value={v} disabled={started} onChange={x => set(x.target.value)}>{list.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>, off = busy || arrived || !legs.length;
  const SCENE: [string, () => void, boolean][] = [['1. Minor accident', () => add('accident'), off], ['2. Road closure', () => add('closed'), off], ['3. Heavy congestion', () => add('congestion', 'severe'), off], ['4. Road reopens', () => change2(events.filter(e => !SHUT.has(e.kind)), 'The road is open again.'), busy || !shutNow], ['5. Unverified report', () => add('unverified'), off]];

  const steps = path && 'steps' in path ? path.steps ?? [] : [], length = legs.length ? legs.reduce((s, l) => s + l.metres, 0) - legs[0].from : 0;
  return <><MapKey has={legend} sim={!feedDown} />{legs.length > 0 && <TrafficKey traffic={parts} simulated />}{started && !arrived && !lostAt && !peek && legs.length > 0 && <TurnBanner simulated steps={steps} driven={length - left.m} whole={length} />}<Cols title={legs.length ? (arrived ? 'Arrived' : `${lostAt ? 'GPS lost' : `${minutes(left.s)} · ${km(left.m)}`}`) : status} first="right" data-mode="simulation" data-status={status} data-clock={clock.toFixed(1)} data-left={left.s.toFixed(1)}>
    <Column side="left">
      <Card name="Simulated drive" sub={started ? 'Reset to change the hospitals' : 'Between two hospitals'} icon="flask" fixed><div className="ends">{field('From (A)', from, id => pick(id, to))}{field('To (B)', to, id => pick(from, id))}<button className="plain" disabled={started} onClick={() => pick(to, from)}>Swap hospitals</button></div></Card>
      <Card name="Scenarios" sub={road ? `On ${road.road === 'unnamed road' ? 'the chosen road' : road.road}` : 'On the road ahead'} icon="play"><div className="pick stack">{SCENE.map(([name, f, no]) => <button key={name} disabled={no} onClick={f}>{name}</button>)}</div></Card>
      <Card name="Change a road" sub={road ? `${roadName(road.road)}, going ${toward(road.direction).toLowerCase()}` : 'Tap a road on the map, or use the road ahead'} icon="road">
        {segments.length > 1 && <fieldset><legend>Direction</legend><div className="pick">{segments.map((s, n) => <button key={s.edge} aria-pressed={!both && n === segment} onClick={() => { setSegment(n); setBoth(false); }}>{toward(s.direction)}</button>)}<button aria-pressed={both} onClick={() => setBoth(!both)}>Both</button></div></fieldset>}
        {road && <button className="link" onClick={() => setSegments([])}>Use the road ahead instead</button>}
        <fieldset><legend>Traffic</legend><div className="pick levels">{(Object.keys(LEVEL) as SimLevel[]).map(l => <button key={l} disabled={off || feedDown} onClick={() => add('congestion', l)}><i style={{ background: COLOUR[l] }} />{LEVEL[l]}</button>)}</div></fieldset>
        <fieldset><legend>Incident</legend><div className="pick stack">{(['unverified', 'accident', 'accident_closed', 'partial', 'works', 'closed'] as SimKind[]).map(k => <button key={k} disabled={off} onClick={() => add(k)}>{KIND[k]}</button>)}</div></fieldset>
        <div className="two"><label>Length<select value={reach} onChange={e => setReach(Number(e.target.value))}>{REACH.map(([n, v]) => <option key={v} value={v}>{n}</option>)}</select></label><label>Lasts<select value={lasts} onChange={e => setLasts(Number(e.target.value))}>{LASTS.map(([n, v]) => <option key={v} value={v}>{n}</option>)}</select></label></div></Card>
      <Card name="Faults" sub="What a real drive can lose" icon="signal"><div className="two"><button className="plain" aria-pressed={!!lostAt} disabled={!started || arrived} onClick={gps}>{lostAt ? 'GPS back' : 'Lose GPS'}</button><button className="plain" aria-pressed={feedDown} disabled={busy} onClick={feed}>{feedDown ? 'Feed back' : 'Lose traffic feed'}</button></div></Card>
      {events.length > 0 && <Card name="Active events" sub={`${events.length} simulated`} icon="bell" fixed><ul className="docs">{events.map(e => { const s = plan?.events.find(x => x.id === e.id); return <li key={e.id}><span><b>{nameOf(e)}</b><small>{s ? `${roadName(s.road)}, ${e.both ? 'both directions' : `going ${toward(s.direction).toLowerCase()}`}` : feedDown ? 'Not known: the feed is lost' : 'Being worked out'}{e.until !== null && `, ${stamp(Math.max(0, e.until - clock))} left`}</small></span><button className="plain" disabled={busy} aria-label={`${SHUT.has(e.kind) ? 'Reopen' : 'End'}: ${nameOf(e)}`} onClick={() => change2(events.filter(x => x.id !== e.id), SHUT.has(e.kind) ? 'The road is open again.' : `Ended: ${nameOf(e).toLowerCase()}.`)}>{SHUT.has(e.kind) ? 'Reopen' : 'End'}</button></li>; })}</ul></Card>}
    </Column>
    <Column side="right"><section className="card review" aria-label="Simulated drive">
      <div className="eta"><div><strong>{lostAt || !legs.length ? '--' : arrived ? 'Here' : minutes(left.s)}</strong><span className="soft">{lostAt ? 'Not known until GPS is back' : arrived ? `After ${minutes(clock)}` : legs.length ? `${km(left.m)} left${legs[here.n].road ? `, on ${legs[here.n].road}` : ''}` : status}</span></div><span className="tag sim" role="status">{status}</span></div>
      {legs.length > 0 && !lostAt && !arrived && <dl className="facts"><dt>Arrives about</dt><dd>{at(clock + left.s)}</dd><dt>Traffic delay</dt><dd className={delay > 30 || shutHere ? 'due' : ''}>{feedDown ? 'Not known' : shutHere ? 'Not known: road closed' : delay > 30 ? `+${minutes(delay)}` : 'None simulated'}</dd></dl>}
      {error && <p className="err" role="alert">{error}</p>}{!legs.length && !busy && <button className="plain" onClick={reset}>Try again</button>}
      {busy && <div className="working" role="status"><i />Comparing the ways</div>}
      {decision && !busy && !(kept && decision.choice === 'offer') && <div className={`note why ${decision.choice}`} ref={told} role="status" data-choice={decision.choice}><b>{{ must: 'The way must change', none: 'No way is left', offer: 'A better way', keep: 'Keep this way' }[decision.choice]}</b><p>{decision.text}</p>{offered && <div className="two">{decision.choice === 'offer' ? <button className="plain" onClick={() => { setKept(true); say('The driver kept the present way.'); }}>Keep</button> : <span />}<button className="main" disabled={busy} onClick={() => change(0)}>Take the new way</button></div>}</div>}
      <div className="two"><button className="main" disabled={busy && !running || arrived || held || !legs.length} onClick={() => (running ? setRunning(false) : go())}><span className="roll"><Icon name={running ? 'pause' : 'play'} />{running ? 'Pause' : started ? 'Resume' : 'Start'}</span></button><button className="plain" onClick={reset}>Reset</button></div>
      <fieldset><legend>Speed</legend><div className="pick four">{FAST.map(f => <button key={f} aria-pressed={speed === f} onClick={() => setSpeed(f)}>{f}×</button>)}</div></fieldset>
      <label className="tick"><input type="checkbox" checked={follow} onChange={e => { setFollow(e.target.checked); if (!e.target.checked) map.recenter(); }} />Follow the ambulance</label></section>
      <Card name="Compare routes" sub={!plan ? 'Calculating' : plan.routes.length ? 'Assumed speeds and simulated traffic' : 'No way is open'} icon="route" fixed><div className="queue">
        {started && plan?.present && <div className="inc way now"><span className="inrow"><b className="mins">{plan.present.passable && plan.present.eta_s !== null ? minutes(left.s) : 'Closed'}</b><b className="far">{km(left.m)}</b></span><span className="soft small">The present way</span></div>}
        {(plan?.routes ?? []).map((r, n) => started && !plan?.present && n === chosen ? null : <button key={n} className="inc way" aria-pressed={!started && n === chosen} disabled={busy || arrived} onClick={() => change(n)}><span className="inrow"><b className="mins">{minutes(r.eta_s)}</b><b className="far">{km(r.metres)}</b></span><span className="range">Range {minutes(r.eta_low_s).replace(' min', '')}–{minutes(r.eta_high_s)}{r.delay_s > 30 && `, +${minutes(r.delay_s)} simulated delay`}</span><span className="soft small">{r.by.length ? `Via ${r.by.join(', ')}` : 'Via local roads'}{started && plan?.present?.eta_s ? ` · ${signed(r.eta_s - left.s)}` : ''}</span></button>)}</div></Card>
      <Card name="What happened" sub="Newest first" icon="log" fixed><ol className="docs told">{notes.map(l => <li key={l.n} className={l.tone}><time>{stamp(l.at)}</time><span>{l.text}</span></li>)}</ol>{!notes.length && <p>Press Start, then try a scenario.</p>}</Card></Column>
    <section className="card simline" aria-label="Timeline"><b>{stamp(clock)}</b><div className="bar" role="progressbar" aria-label="Part of the drive done" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((clock / whole) * 100)}><i style={{ width: `${Math.min(100, (clock / whole) * 100)}%` }} />{notes.filter(n => n.tone).map(n => <span key={n.n} className={n.tone} style={{ left: `${Math.min(100, (n.at / whole) * 100)}%` }} title={`${stamp(n.at)} ${n.text}`} />)}</div><b>{lostAt ? '--' : stamp(whole)}</b></section>
    <Zoom /></Cols></>;
}
