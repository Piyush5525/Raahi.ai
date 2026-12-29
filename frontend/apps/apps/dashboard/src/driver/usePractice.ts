import { ApiError, bearing, errorText, lineLength, locateOnLine, pointAt, toLine, type LatLon, type LngLat, type TripView } from '@raahi/shared';
import { useCallback, useEffect, useRef, useState } from 'react';
import { server } from '../config';
import { useWords } from '../language/driver';

export interface Place { name: string; at: LngLat }
export type Phase = 'choose' | 'preview' | 'drive' | 'ended';
interface Kept { id: string; goal: Place; from: Place; started: boolean }
const KEY = 'raahi.practice', PLACE = 'raahi.practice.at', TICK_MS = 500, SEND_MS = 1000, SHOW_OLD_MS = 9000;
const read = <T,>(key: string): T | null => { try { return JSON.parse(sessionStorage.getItem(key) ?? 'null') as T | null; } catch { return null; } };
const write = (key: string, v: unknown) => { try { if (v === null) sessionStorage.removeItem(key); else sessionStorage.setItem(key, JSON.stringify(v)); } catch { /* private window */ } };
/** Where the SIMULATED ambulance of the practice drive stands, for a report about its road. */
export const practicePlace = () => read<LngLat>(PLACE);
const swap = ([a, b]: readonly number[]): [number, number] => [b, a];
const metres = (line: LngLat[]) => lineLength(line) * 1000;

/**
 * A practice drive: a SIMULATED ambulance that this browser moves along the way that the server gives, on the demonstration server only.
 * The server decides about the way, as it would for a real vehicle: closures, gates, traffic, a lost position and a wrong direction.
 */
export function usePractice() {
  const { t } = useWords();
  const [trip, setTrip] = useState<TripView | null>(null), [phase, setPhase] = useState<Phase>('choose'), [goal, setGoal] = useState<Place | null>(null), [from, setFrom] = useState<Place | null>(null);
  const [car, setCar] = useState<{ at: LngLat; heading?: number } | null>(null), [driven, setDriven] = useState(0), [running, setRunning] = useState(false), [speed, setSpeed] = useState(1), [gpsLost, setGpsLost] = useState(false), [backwards, setBackwards] = useState(false);
  const [old, setOld] = useState<LngLat[] | null>(null), [offline, setOffline] = useState(false), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  /** Which roads this person has slowed down in the practice drive. */
  const [jams, setJams] = useState<Record<string, 'slow' | 'heavy'>>({});
  const now = useRef<TripView | null>(null), along = useRef(0), lastLine = useRef<LngLat[]>([]), heading = useRef<number | undefined>(undefined), shown = useRef<LngLat | null>(null), seq = useRef(Date.now()), set = useRef({ running, speed, gpsLost, backwards });
  set.current = { running, speed, gpsLost, backwards };
  /** The place that is on its way to the server, and whether this screen ends or has ended the drive: after that no place is sent, until the next drive. */
  const onItsWay = useRef<Promise<void> | null>(null), ending = useRef(false);

  /** Takes what the server says, unless something newer is on the screen already. */
  const take = useCallback((next: TripView) => {
    const was = now.current;
    if (!was || next.id !== was.id || next.revision < was.revision || was.status === 'ended' || (next.route && was.route && next.route.version < was.route.version)) return;
    if (next.route && next.route.version !== was.route?.version) {
      const line = toLine(next.route.coords), here = pointAt(lastLine.current, along.current / 1000);
      if (was.route) setOld(toLine(was.route.coords));
      along.current = locateOnLine(line, here ?? line[0]).km * 1000;
      lastLine.current = line;
      setBackwards(false);
    }
    now.current = next;
    setTrip(next);
  }, []);
  const start = useCallback((made: TripView, a: Place, b: Place, at: LngLat, go: Phase) => {
    ending.current = false; now.current = made; lastLine.current = made.route ? toLine(made.route.coords) : []; along.current = lastLine.current.length ? locateOnLine(lastLine.current, at).km * 1000 : 0; heading.current = undefined; shown.current = at;
    setTrip(made); setFrom(a); setGoal(b); setCar({ at }); setDriven(along.current); setOld(null); setGpsLost(false); setBackwards(false); setRunning(false); setPhase(go); setError(''); setJams({});
  }, []);
  const forget = useCallback(() => { write(KEY, null); write(PLACE, null); now.current = null; setTrip(null); setCar(null); setRunning(false); setOld(null); }, []);

  // after a reload, or back from the report page
  useEffect(() => {
    const kept = read<Kept>(KEY);
    if (!kept) return;
    let over = false;
    server.trip(kept.id).then(s => {
      if (over) return;
      if (s.status !== 'active') return forget();
      const p = s.position as { lat: number; lon: number } | null, at: LngLat = p ? [p.lon, p.lat] : kept.from.at;
      start(s, kept.from, kept.goal, at, kept.started ? 'drive' : 'preview');
    }).catch(() => { if (!over) forget(); });
    return () => { over = true; };
  }, [start, forget]);

  const id = trip?.status === 'active' ? trip.id : undefined;
  useEffect(() => (id ? server.tripEvents(id, take, up => setOffline(!up)) : undefined), [id, take]);
  /** The server does not know this drive any more: its way must not stay on the screen as if it were current. */
  const gone = useCallback(() => { forget(); setPhase('choose'); setError(t.away); }, [forget, t]);
  // the news that a drive is over may come before a place is refused; when this screen ends the drive itself, it goes on by itself
  useEffect(() => { 
    if (!trip || trip.status === 'active' || ending.current) return;
    if (trip.arrived) { forget(); setPhase('ended'); } else gone();
  }, [trip, gone, forget]);

  useEffect(() => {
    if (!id || phase !== 'drive') return;
    let last = performance.now(), sent = 0, sending = false, over = false;
    const timer = setInterval(() => {
      const passed = Math.min(5, (performance.now() - last) / 1000), s = set.current, state = now.current;
      last = performance.now();
      if (!state || state.status !== 'active') return;
      const route = state.route, line = lastLine.current, held = state.alerts.some(a => a.wrong_way);
      if (s.running && line.length > 1 && (route || held)) {
        const pace = (route ? route.metres / Math.max(route.eta_s, 1) : 8) * s.speed * (s.backwards ? -1 : 1), before = along.current;
        along.current = Math.max(0, Math.min(metres(line), before + pace * passed));
        const at = pointAt(line, along.current / 1000);
        if (!s.gpsLost) {
          const was = pointAt(line, before / 1000);
          if (lineLength([was, at]) > 0.001) heading.current = bearing(was, at);
          shown.current = at;
          setCar({ at, heading: heading.current });
          setDriven(along.current);
          write(PLACE, at);
        }
      }
      if (sending || ending.current || performance.now() - sent < SEND_MS) return;
      sending = true; sent = performance.now(); seq.current += 1;
      const p = shown.current;
      onItsWay.current = server.tripLocation(state.id, s.gpsLost || !p ? { seq: seq.current, gps_lost: true } : { seq: seq.current, lat: p[1], lon: p[0], ...(heading.current === undefined ? {} : { heading: heading.current }) })
        .then(x => { if (!over) { take(x); setOffline(false); } })
        .catch(e => { if (over) return; const code = e instanceof ApiError ? e.status : 0; if (code === 404 || code === 409) gone(); else if (code !== 401) setOffline(true); })
        .finally(() => { sending = false; });
    }, TICK_MS);
    return () => { over = true; clearInterval(timer); };
  }, [id, phase, take, gone]);
  useEffect(() => { if (!old) return; const timer = setTimeout(() => setOld(null), SHOW_OLD_MS); return () => clearTimeout(timer); }, [old]);

  const run = async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); } };
  const end = (arrived = false) => run(async () => {
    const mine = now.current;
    ending.current = true;
    try { await Promise.race([onItsWay.current, new Promise(done => setTimeout(done, 3000))]); if (mine) await server.endTrip(mine.id); } catch (e) { ending.current = false; throw e; }
    forget();
    setPhase(arrived || phase === 'drive' ? 'ended' : 'choose');
  });
  useEffect(() => { if (trip?.arrived && trip.status === 'active' && phase === 'drive') void end(true); }, [trip?.arrived, trip?.status, phase]);
  return {
    trip, phase, goal, from, car, driven, running, speed, gpsLost, backwards, old, offline, error, busy, jams, setSpeed, setGpsLost, setBackwards, setError, end,
    plan: (a: Place, b: Place) => run(async () => { const made = await server.startTrip(swap(a.at) as LatLon, swap(b.at) as LatLon); write(KEY, { id: made.id, goal: b, from: a, started: false } satisfies Kept); start(made, a, b, a.at, 'preview'); }),
    go: () => { if (now.current && goal && from) write(KEY, { id: now.current.id, goal, from, started: true } satisfies Kept); setPhase('drive'); setRunning(true); },
    pause: () => setRunning(false), resume: () => setRunning(true),
    again: () => { setGoal(null); setPhase('choose'); },
    answer: (accept: boolean) => run(async () => {
      const mine = now.current;
      if (!mine?.offer) return;
      try { take(await server.detour(mine.id, mine.offer.id, accept)); } catch (e) { if (e instanceof ApiError && e.status === 409) throw new Error(t.offerGone); throw e; }
    }),
    keepOld: () => run(async () => { if (now.current) take(await server.keepOldRoute(now.current.id)); }),
    traffic: (level: 'slow' | 'heavy' | 'clear', road?: string) => run(async () => { if (now.current) take(await server.practiceTraffic(now.current.id, level, level === 'clear' ? undefined : road)); setJams(j => (level === 'clear' || !road ? {} : { ...j, [road]: level })); }),
  };
}
export type Practice = ReturnType<typeof usePractice>;
