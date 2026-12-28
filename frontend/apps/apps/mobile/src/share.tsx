import { errorText, type DutyFix } from '@raahi/shared';
import * as Location from 'expo-location';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Linking } from 'react-native';
import { server } from './config';

/** `off`, `asking`, `on` with real positions going out, or why none does. */
export type ShareState = 'off' | 'asking' | 'on' | 'denied' | 'blocked' | 'nowhere' | 'failed';
interface Share { state: ShareState; error: string; fix: DutyFix | null; sentAt: number; /** The hospital whose verified boundary the phone is inside. */ inside: string | null; start(): void; stop(): Promise<void>; setJob(id: string | null): void }
const Ctx = createContext<Share>({ state: 'off', error: '', fix: null, sentAt: 0, inside: null, start: () => {}, stop: () => Promise.resolve(), setJob: () => {} });
export const useShare = () => useContext(Ctx);
const known = (n: number | null) => (n === null || !Number.isFinite(n) || n < 0 ? null : n);

/**
 * The real place of this phone, sent only while the driver has switched it on and the app is open. When the phone gives nothing, nothing is
 * sent: no place is made up, and an old one is not sent again as new.
 */
export function ShareProvider({ children }: { children: ReactNode }) {
  const [on, setOn] = useState(0), [state, setState] = useState<ShareState>('off'), [error, setError] = useState(''), [fix, setFix] = useState<DutyFix | null>(null), [sentAt, setSentAt] = useState(0), [inside, setInside] = useState<string | null>(null), job = useRef<string | null>(null);
  useEffect(() => { server.duty().then(d => { if (d.sharing) setOn(1); }).catch(e => setError(errorText(e))); }, []);
  useEffect(() => {
    if (!on) return;
    let over = false, busy = false, last = 0, watch: Location.LocationSubscription | null = null;
    const take = (l: Location.LocationObject) => {
      if (over || busy || Date.now() - last < 3000) return;
      last = Date.now(); busy = true;
      const c = l.coords, f: DutyFix = { lat: c.latitude, lon: c.longitude, age_s: Math.max(0, (Date.now() - l.timestamp) / 1000), accuracy_m: known(c.accuracy), speed_kmh: known(c.speed) === null ? null : c.speed! * 3.6, heading: known(c.heading) };
      setFix(f);
      const sent = job.current ? server.sendPosition(job.current, { ...f, seq: Date.now() }).then(r => setInside(r.inside_hospital ?? null)) : server.shareLocation(true, f).then(() => setInside(null));
      sent.then(() => { if (!over) { setState('on'); setError(''); setSentAt(Date.now()); } }).catch(e => { if (!over) { setState('failed'); setError(errorText(e)); } }).finally(() => { busy = false; });
    };
    void (async () => {
      setState('asking');
      const may = await Location.requestForegroundPermissionsAsync();
      if (over) return;
      if (!may.granted) return setState(may.canAskAgain ? 'denied' : 'blocked');
      if (!(await Location.hasServicesEnabledAsync())) return setState('nowhere');
      await server.shareLocation(true);
      const w = await Location.watchPositionAsync({ accuracy: Location.Accuracy.BestForNavigation, timeInterval: 5000, distanceInterval: 0 }, take, () => { if (!over) setState('nowhere'); });
      if (over) w.remove(); else watch = w;
    })().catch(e => { if (!over) { setState('failed'); setError(errorText(e)); } });
    return () => { over = true; watch?.remove(); };
  }, [on]);
  const start = useCallback(() => { setError(''); if (state === 'blocked') void Linking.openSettings(); setOn(n => n + 1); }, [state]);
  const stop = useCallback(async () => { setOn(0); setState('off'); setFix(null); setInside(null); try { await server.shareLocation(false); setError(''); } catch (e) { setError(errorText(e)); } }, []);
  const setJob = useCallback((id: string | null) => { job.current = id; if (!id) setInside(null); }, []);
  return <Ctx.Provider value={useMemo(() => ({ state, error, fix, sentAt, inside, start, stop, setJob }), [state, error, fix, sentAt, inside, start, stop, setJob])}>{children}</Ctx.Provider>;
}
