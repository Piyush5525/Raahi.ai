import { errorText, type Duty, type DutyFix } from '@raahi/shared';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { server } from './config';

/** `off`, `asking` the browser, `on` with real positions going out, or why none does. */
export type ShareState = 'off' | 'asking' | 'on' | 'denied' | 'nowhere' | 'unsafe' | 'failed';
interface Share { state: ShareState; error: string; duty: Duty | null; fix: DutyFix | null; sentAt: number; /** The hospital whose verified boundary the phone is inside. */ inside: string | null; /** The demonstration server takes no real positions. */ usable: boolean; start(): void; stop(): void; setJob(id: string | null): void }
const Ctx = createContext<Share>({ state: 'off', error: '', duty: null, fix: null, sentAt: 0, inside: null, usable: false, start: () => {}, stop: () => {}, setJob: () => {} });
export const useShare = () => useContext(Ctx);
/**
 * The real place of this device, sent only while its driver has switched it on. It runs on every page of the driver. Nothing is sent
 * when the browser gives nothing: no place is made up, and an old one is not sent again as new.
 */
export function ShareProvider({ usable, children }: { usable: boolean; children: ReactNode }) {
  const [forJob, setForJob] = useState<string | null>(null);
  const [state, setState] = useState<ShareState>('off'), [error, setError] = useState(''), [duty, setDuty] = useState<Duty | null>(null), [fix, setFix] = useState<DutyFix | null>(null), [sentAt, setSentAt] = useState(0), [inside, setInside] = useState<string | null>(null), [on, setOn] = useState(false), job = useRef<string | null>(null);
  useEffect(() => { if (usable) server.duty().then(d => { setDuty(d); if (d.sharing) setOn(true); }).catch(e => setError(errorText(e))); }, [usable]);
  useEffect(() => {
    if (!on) return;
    if (!isSecureContext) { setState('unsafe'); return; } if (!('geolocation' in navigator)) { setState('nowhere'); return; }
    setState('asking'); let last = 0, busy = false;
    const id = navigator.geolocation.watchPosition(p => {
      if (busy || Date.now() - last < 3000) return; last = Date.now(); busy = true;
      const c = p.coords, f: DutyFix = { lat: c.latitude, lon: c.longitude, age_s: Math.max(0, (Date.now() - p.timestamp) / 1000), accuracy_m: Number.isFinite(c.accuracy) ? c.accuracy : null, speed_kmh: c.speed === null || Number.isNaN(c.speed) ? null : c.speed * 3.6, heading: c.heading === null || Number.isNaN(c.heading) ? null : c.heading };
      setFix(f);
      const send = job.current ? server.sendPosition(job.current, { ...f, seq: Date.now() }).then(r => { setInside(r.inside_hospital ?? null); }) : server.shareLocation(true, f).then(d => { setDuty(d); setInside(null); });
      send.then(() => { setState('on'); setError(''); setSentAt(Date.now()); }).catch(e => { setState('failed'); setError(errorText(e)); }).finally(() => { busy = false; });
    }, e => { setState(e.code === 1 ? 'denied' : 'nowhere'); }, { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 });
    return () => navigator.geolocation.clearWatch(id);
  }, [on, forJob]); // a new job asks the device again at once: it may stand still, and then says nothing by itself
  const start = useCallback(() => { setError(''); setOn(false); setTimeout(() => setOn(true), 0); server.shareLocation(true).then(setDuty).catch(e => setError(errorText(e))); }, []);
  const stop = useCallback(() => { setOn(false); setState('off'); setFix(null); setInside(null); server.shareLocation(false).then(d => { setDuty(d); setError(''); }).catch(e => setError(errorText(e))); }, []);
  const setJob = useCallback((id: string | null) => { job.current = id; setForJob(id); if (!id) setInside(null); }, []);
  return <Ctx.Provider value={useMemo(() => ({ state, error, duty, fix, sentAt, inside, usable, start, stop, setJob }), [usable, state, error, duty, fix, sentAt, inside, start, stop, setJob])}>{children}</Ctx.Provider>;
}
