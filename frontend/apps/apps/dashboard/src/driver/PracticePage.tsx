import { lineLength, toLine, type LngLat, type TripAlert, type TurnStep } from '@raahi/shared';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { TurnBanner } from '../components/Directions';
import { Icon } from '../components/icons';
import { Card, Cols, Column, km, usePoll, Zoom } from '../components/ui';
import { server } from '../config';
import { fill, useWords } from '../language/driver';
import { say } from '../language/voice';
import { alertWords, gateWords, minuteWords, timesOf } from '../language/way';
import type { AheadPart } from '../model/ahead';
import type { Line } from '../model/engine';
import { TrafficKey } from '../components/TrafficKey';
import { useSpokenTurns, useSpokenWarning } from './guide';
import { usePractice, type Place, type Practice } from './usePractice';
import './driver.css';

// what was spoken in this window, so that a reload does not say it again
const HEARD = 'raahi.practice.heard';
const heard = () => { try { return new Set(JSON.parse(sessionStorage.getItem(HEARD) ?? '[]') as string[]); } catch { return new Set<string>(); } };
const keep = (all: Set<string>) => { try { sessionStorage.setItem(HEARD, JSON.stringify([...all].slice(-60))); } catch { /* private window */ } };

/** The most urgent first. */
const URGENCY: Record<string, number> = { no_route: 0, route_changed: 1, warning: 2, partial: 2, fastest: 3, gate: 4 };
const SPEEDS = [1, 5, 10], LOOK_MS = 8000;
const clockIn = (s: number) => new Date(Date.now() + s * 1000).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false });

/** Practising with a SIMULATED ambulance: every warning and every change of the way that a driver can meet. Only on the demonstration server. */
export function PracticePage() {
  const p = usePractice(), { t, lang } = useWords(), { map } = useMap(), [ride, setRide] = useState(true), { trip, phase } = p, route = trip?.route ?? null;
  const line = useMemo(() => toLine(route?.coords ?? []), [route?.version, trip?.id]), offer = trip?.offer ?? null;
  // metres from the start of the line, so that a turn keeps its place while the vehicle moves
  const steps = useMemo<TurnStep[]>(() => (route?.turns ?? []).map(x => ({ m: p.driven + x.in_m, turn: x.action, road: x.road })), [route]);
  const driving = phase === 'drive';
  // a new offer is shown on the whole way first: the other way is mostly out of sight behind the ambulance
  const [look, setLook] = useState(false);
  useEffect(() => { if (!driving || !offer) return setLook(false); setLook(true); const timer = setTimeout(() => setLook(false), LOOK_MS); return () => clearTimeout(timer); }, [driving, offer?.id]);
  useSpokenTurns(steps, p.driven, `${trip?.id}:${route?.version}`, driving && !!route);
  useSpokenWarning(t.gpsLost, driving && p.gpsLost);
  useSpokenWarning(t.offline, driving && p.offline);

  // each warning is spoken once
  const told = useRef(heard());
  const words = (a: TripAlert) => alertWords(t, lang, a, offer?.saving_s);
  useEffect(() => {
    if (!driving || !trip) return;
    for (const a of trip.alerts) {
      const key = `${trip.id}:${a.id}`;
      if (told.current.has(key)) continue;
      told.current.add(key);
      keep(told.current);
      say(words(a), a.kind === 'no_route');
    }
  }, [driving, trip?.alerts.map(a => a.id).join()]);
  useEffect(() => { if (phase === 'ended') say(t.ended); }, [phase]);

  // the simulated traffic along the way: the roads that this person has slowed down, from one turn to the next
  const traffic = useMemo<AheadPart[]>(() => {
    const whole = lineLength(line), ends = [{ m: 0, road: '' }, ...steps];
    return ends.map((s, n) => ({ fromKm: s.m / 1000, toKm: (ends[n + 1]?.m ?? whole * 1000) / 1000, level: p.jams[s.road] ?? 'clear' }));
  }, [line, steps, p.jams]);
  const lines = useMemo<Line[]>(() => [
    ...(p.old ? [{ id: 'old', line: p.old, tone: 'other' as const }] : []), ...(line.length ? [{ id: 'way', line, tone: 'main' as const, traffic }] : []),
    ...(offer ? [{ id: 'offer', line: toLine(offer.coords), tone: 'other' as const, color: '#0a8fd6', tag: minuteWords(t, offer.eta_s) }] : []), ...(trip?.closed ?? []).map((c, n) => ({ id: `shut${n}`, line: toLine(c), tone: 'closed' as const })),
  ], [p.old, line, traffic, t, offer?.id, trip?.closed.length]);
  const gates = trip?.gates ?? [];
  useScene(useMemo(() => ({
    hospitals: [p.from && { id: 'from', name: p.from.name, at: p.from.at, tone: 'from' as const }, p.goal && { id: 'to', name: p.goal.name, at: p.goal.at, tone: 'to' as const }].filter(h => !!h), lines,
    incidents: gates.map(g => ({ id: g.id, path: [[g.lon, g.lat], [g.lon, g.lat]] as LngLat[], status: 'partial' as const, road: gateWords(g.label, lang), needsReview: false })),
    car: p.car ? { at: p.car.at, lost: p.gpsLost, heading: p.car.heading, ...(route ? { big: minuteWords(t, route.eta_s), small: `SIMULATED, ${km(route.metres)}` } : {}) } : null, follow: driving && ride && !p.old && !look,
  }), [p.from, p.goal, lines, gates.map(g => g.id).join(), p.car, p.gpsLost, driving, ride, p.old, look, lang, route && minuteWords(t, route.eta_s), route && km(route.metres)]));
  // the whole way before the start, and both ways for a moment when the way changes
  useEffect(() => { const all = [...line, ...(p.old ?? []), ...(offer ? toLine(offer.coords) : [])]; if (all.length && (!driving || p.old || !ride || look)) map.fit(all); }, [line, !!p.old, driving, ride, look, offer?.id, map]);

  const alerts = [...(trip?.alerts ?? [])].filter(a => a.kind !== 'offer').sort((a, b) => (URGENCY[a.kind] ?? 9) - (URGENCY[b.kind] ?? 9));
  const title = driving && route ? `${minuteWords(t, route.eta_s)} · ${km(route.metres)}` : t.practice;
  return (
    <>
      {driving && route && steps.length > 0 && <TurnBanner steps={steps} driven={p.driven} whole={p.driven + route.metres} />}
      {line.length > 1 && <TrafficKey traffic={traffic} simulated />}
      <Cols title={title} first="right" data-phase={phase} data-version={route ? String(route.version) : undefined}>
        <Column side="left">{driving ? <Situations p={p} /> : null}</Column>
        <Column side="right">
          <section className="card review practice" aria-label={t.practice}>
            <div className="inrow"><h2>{phase === 'preview' ? t.preview : t.practice}</h2><span className="tag sim">SIMULATED</span></div>
            {p.error && <p className="err" role="alert">{p.error}</p>}
            {phase === 'choose' && <Choose p={p} />}
            {phase === 'ended' && <><p><b>{t.ended}</b></p><button className="main" onClick={p.again}>{t.newDrive}</button></>}
            {(driving || phase === 'preview') && trip && (
              <>
                {driving && p.offline && <p className="warnbox bad" role="alert" data-warning="offline"><Icon name="closed" /><b>{t.offline}</b></p>}
                {driving && p.gpsLost && <p className="warnbox" role="alert" data-warning="gps"><Icon name="partial" /><b>{t.gpsLost}</b></p>}
                {alerts.slice(0, 3).map(a => <Alert key={a.id} a={a} text={words(a)} gates={a.kind === 'gate' || a.locked_gate ? gates.map(g => gateWords(g.label, lang)) : []} busy={p.busy} onKeep={a.keep_old ? p.keepOld : undefined} />)}
                {driving && offer && (
                  <div className="warnbox news" role="alertdialog" aria-label={t.accept} data-warning="offer">
                    <p><Icon name="route" /><b>{fill(t.offer, { min: Math.max(1, Math.round(offer.saving_s / 60)) })}</b></p>
                    {timesOf(t, offer) && <p>{timesOf(t, offer)}</p>}
                    {!!offer.gates?.length && <p>{t.gate}</p>}
                    <div className="two"><button className="plain" disabled={p.busy} onClick={() => void p.answer(false)}>{t.reject}</button><button className="main" disabled={p.busy} onClick={() => void p.answer(true)}>{t.accept}</button></div>
                  </div>
                )}
                {route && (
                  <>
                    <div className="figures3">
                      <div><b data-figure="time">{minuteWords(t, route.eta_s)}</b><span>{t.time}</span></div>
                      <div><b data-figure="arrive">{clockIn(route.eta_s)}</b><span>{t.arrive}</span></div>
                      <div><b data-figure="far">{km(route.metres)}</b><span>{t.distance}</span></div>
                    </div>
                    <p className="quietbox">{fill(t.range, { a: minuteWords(t, route.eta_low_s), b: minuteWords(t, route.eta_high_s) })}. {t.notChecked}</p>
                  </>
                )}
                {phase === 'preview' ? <Start p={p} can={!!route} /> : <Controls p={p} ride={ride} onRide={setRide} />}
              </>
            )}
          </section>
        </Column>
        <Zoom />
      </Cols>
    </>
  );
}

function Alert({ a, text, gates, busy, onKeep }: { a: TripAlert; text: string; gates: string[]; busy: boolean; onKeep?: () => void }) {
  const { t } = useWords(), bad = a.kind === 'no_route', news = a.kind === 'route_changed' || a.kind === 'fastest', times = timesOf(t, a);
  return (
    <div className={`warnbox ${bad ? 'bad' : news ? 'news' : ''}`} role={bad ? 'alert' : 'status'} data-warning={a.wrong_way ? 'wrong-way' : a.locked_gate ? 'locked-gate' : a.withdrawn ? 'withdrawn' : a.kind}>
      <p className="inrow"><Icon name={bad ? 'closed' : news ? 'route' : 'partial'} /><b>{text}</b></p>
      {times && <p>{times}</p>}
      {gates.length > 0 && <ul>{gates.slice(0, 4).map((g, n) => <li key={n}>{g}</li>)}</ul>}
      {onKeep && <button className="plain" disabled={busy} onClick={onKeep}>{t.keepOld}</button>}
    </div>
  );
}

function Choose({ p }: { p: Practice }) {
  const { t } = useWords(), { data, error, again } = usePoll(() => server.hospitals(), 300000, []), [a, setA] = useState(''), [b, setB] = useState('');
  const place = (id: string): Place | null => { const h = data?.find(x => x.hospital_id === id); return h ? { name: h.name, at: [h.campus.lon, h.campus.lat] } : null; };
  const from = place(a), to = place(b);
  const field = (name: string, v: string, set: (v: string) => void, not: string) => <label>{name}<select value={v} onChange={e => set(e.target.value)}><option value="">{t.choose}</option>{(data ?? []).filter(h => h.hospital_id !== not).map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>;
  return (
    <>
      <p className="quietbox">{t.practiceNote}</p>
      {error && <p className="err" role="alert">{error} <button className="link" onClick={() => void again()}>{t.again}</button></p>}
      {field(t.from, a, setA, b)}
      {field(t.to, b, setB, a)}
      <button className="main" disabled={!from || !to || p.busy} onClick={() => void p.plan(from!, to!)}>{t.plan}</button>
    </>
  );
}
const Start = ({ p, can }: { p: Practice; can: boolean }) => {
  const { t } = useWords();
  return <div className="two"><button className="plain" disabled={p.busy} onClick={() => void p.end()}>{t.cancel}</button><button className="main" disabled={!can} onClick={p.go}><span className="roll"><Icon name="play" />{t.start}</span></button></div>;
};
function Controls({ p, ride, onRide }: { p: Practice; ride: boolean; onRide(on: boolean): void }) {
  const { t } = useWords(), [ending, setEnding] = useState(false);
  if (ending) return <div className="note"><p><b>{t.endQ}</b></p><div className="two"><button className="main" onClick={() => setEnding(false)}>{t.keepDriving}</button><button className="plain" disabled={p.busy} onClick={() => void p.end()}>{t.endYes}</button></div></div>;
  return (
    <>
      <div className="two"><button className="main" onClick={p.running ? p.pause : p.resume}><span className="roll"><Icon name={p.running ? 'pause' : 'play'} />{p.running ? t.pause : t.resume}</span></button><button className="plain" aria-pressed={!ride} onClick={() => onRide(!ride)}>{ride ? t.whole : t.ride}</button></div>
      <div className="two"><button className="plain" onClick={() => { location.hash = '/report'; }}>{t.report}</button><button className="plain" onClick={() => setEnding(true)}>{t.end}</button></div>
    </>
  );
}

/** What can go wrong, to be tried by hand. */
function Situations({ p }: { p: Practice }) {
  const { t } = useWords(), ahead = [...new Set((p.trip?.route?.turns ?? []).map(x => x.road).filter(r => r && r !== 'unnamed road' && !/^\s*(rotary|roundabout)\b/i.test(r)))], [road, setRoad] = useState(''), on = ahead.includes(road) ? road : ahead[0];
  return (
    <Card name={t.try} sub={t.trySub} icon="flask">
      <button className="plain" aria-pressed={p.gpsLost} onClick={() => p.setGpsLost(!p.gpsLost)}>{p.gpsLost ? t.gain : t.lose}</button>
      <button className="plain" aria-pressed={p.backwards} onClick={() => p.setBackwards(!p.backwards)}>{p.backwards ? t.forward : t.wrong}</button>
      <fieldset>
        <legend>{t.traffic}</legend>
        <select aria-label={t.traffic} value={on ?? ''} disabled={!ahead.length} onChange={e => setRoad(e.target.value)}>{ahead.map(r => <option key={r}>{r}</option>)}</select>
        <div className="pick three">{(['slow', 'heavy', 'clear'] as const).map(l => <button key={l} disabled={p.busy || (l !== 'clear' && !on)} onClick={() => void p.traffic(l, on)}>{t[l]}</button>)}</div>
      </fieldset>
      <fieldset><legend>{t.speed}</legend><div className="pick three">{SPEEDS.map(s => <button key={s} aria-pressed={p.speed === s} onClick={() => p.setSpeed(s)}>{s === 1 ? t.real : fill(t.times, { n: s })}</button>)}</div></fieldset>
    </Card>
  );
}
