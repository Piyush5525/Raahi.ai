import { begin, errorText, step, summary, type JourneyRow, type JourneyRun } from '@raahi/shared';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import * as Location from 'expo-location';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { server } from './config';

interface Trip { on: JourneyRun | null; last: JourneyRow | null; bad: string; start(to: string, name: string): Promise<void>; end(finished: boolean): Promise<void> }
const Ctx = createContext<Trip>({ on: null, last: null, bad: '', start: () => Promise.resolve(), end: () => Promise.resolve() });
export const useTrip = () => useContext(Ctx);
const vague = (n: number | null) => (n === null || !Number.isFinite(n) || n < 0 ? null : n);

/**
 * A test journey without a patient. The phone counts by itself, also while there is no connection; its places never leave it, only numbers do.
 * It lives above the tabs. When the app is closed the count is gone, and the journey can only be discarded: nothing is guessed.
 */
export function TripProvider({ children }: { children: ReactNode }) {
  const [on, setOn] = useState<JourneyRun | null>(null), [last, setLast] = useState<JourneyRow | null>(null), [bad, setBad] = useState(''), live = useRef<JourneyRun | null>(null);
  const put = useCallback((r: JourneyRun | null) => { live.current = r; setOn(r); }, []);
  useEffect(() => {
    if (!on) return;
    let over = false, watch: Location.LocationSubscription | null = null;
    void activateKeepAwakeAsync('journey');
    Location.watchPositionAsync({ accuracy: Location.Accuracy.BestForNavigation, timeInterval: 2000, distanceInterval: 0 }, l => { if (over || !live.current) return; setBad(''); put(step(live.current, { lat: l.coords.latitude, lon: l.coords.longitude, at: l.timestamp, accuracy_m: vague(l.coords.accuracy) })); }, () => { if (!over) setBad('No GPS signal.'); })
      .then(w => { if (over) w.remove(); else watch = w; }).catch(e => { if (!over) setBad(errorText(e)); });
    return () => { over = true; watch?.remove(); void deactivateKeepAwake('journey'); };
  }, [on?.id, put]);
  const start = useCallback(async (to: string, name: string) => {
    if (!(await Location.requestForegroundPermissionsAsync()).granted) throw new Error('Location is not allowed. Allow it for RAAHI in the phone settings.');
    if (!(await Location.hasServicesEnabledAsync())) throw new Error('Location is switched off on this phone.');
    const l = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
    const s = await server.startJourney(to, { lat: l.coords.latitude, lon: l.coords.longitude, age_s: Math.max(0, (Date.now() - l.timestamp) / 1000) });
    setLast(null); setBad(''); put(begin(s, name, Date.now()));
  }, [put]);
  const end = useCallback(async (finished: boolean) => { const r = live.current; if (!r) return; setLast(await server.endJourney(r.id, summary(r, Date.now(), finished))); put(null); }, [put]);
  return <Ctx.Provider value={useMemo(() => ({ on, last, bad, start, end }), [on, last, bad, start, end])}>{children}</Ctx.Provider>;
}
