import { errorText } from '@raahi/shared';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type PointerEvent, type ReactNode, type UIEvent } from 'react';
import { calm as still } from '../model/engine';
import { Icon, type IconName } from './icons';
import { useMap } from './CityMap';

export const calm = still();
export const ToastContext = createContext<(message: string) => void>(() => {});
export const useToast = () => useContext(ToastContext);

/** Click effect: two rings spread from the pointer. */
export const ripple = (root: HTMLElement | null) => (e: PointerEvent) => {
  if (calm || !(e.target as Element).closest('button') || !root) return;
  for (let n = 0; n < 2; n++) { const s = document.createElement('span'); s.className = 'fx'; s.style.left = `${e.clientX}px`; s.style.top = `${e.clientY}px`; root.append(s); setTimeout(() => s.remove(), 750); }
};
/** Cards tilt a little towards the mouse. */
export const tilt = (root: HTMLElement | null) => (e: PointerEvent) => {
  if (calm || e.pointerType !== 'mouse') return;
  const c = (e.target as Element).closest<HTMLElement>('.col .card');
  root?.querySelectorAll<HTMLElement>('.card[data-tilt]').forEach(o => { if (o !== c) { o.style.removeProperty('--rx'); o.style.removeProperty('--ry'); delete o.dataset.tilt; } });
  if (!c) return;
  const r = c.getBoundingClientRect(), m = r.height > 330 ? 1.6 : 5;
  c.dataset.tilt = '1'; c.style.setProperty('--ry', `${((e.clientX - r.left) / r.width - 0.5) * m * 1.3}deg`); c.style.setProperty('--rx', `${(0.5 - (e.clientY - r.top) / r.height) * m}deg`);
};
/** Cards lean back in 3D as they scroll past the edge of their column. */
export function Column({ side, children }: { side: 'left' | 'right'; children: ReactNode }) {
  const lean = (e: UIEvent<HTMLDivElement>) => {
    const col = e.currentTarget;
    if (calm || col.scrollHeight <= col.clientHeight) return;
    col.querySelectorAll<HTMLElement>('.card').forEach(c => {
      const h = c.offsetHeight, t = c.offsetTop - col.scrollTop, m = h > 330 ? 7 : 38, a = Math.min(1, Math.max(0, -t / h)), b = Math.min(1, Math.max(0, (t + h - col.clientHeight) / h));
      c.style.setProperty('--sx', `${a * m - b * m}deg`); c.style.setProperty('--sc', String(1 - Math.max(a, b) * (h > 330 ? 0.02 : 0.1))); c.style.transformOrigin = a > b ? '50% 100%' : '50% 0';
    });
  };
  return <div className={`col ${side}`} onScroll={lean}>{children}</div>;
}
export function Card({ name, sub, icon, children, fixed }: { name: string; sub?: string; icon: IconName; children: ReactNode; fixed?: boolean }) {
  const [on, setOn] = useState(true);
  return <section className="card" aria-label={name}><div className="cardhead"><span className="tile"><Icon name={icon} /></span><div><h2>{name}</h2>{sub && <p>{sub}</p>}</div>{!fixed && <button className="switch" role="switch" aria-checked={on} aria-label={`Show ${name.toLowerCase()}`} onClick={() => setOn(!on)}><i /></button>}</div>{(on || fixed) && children}</section>;
}
export function Zoom() {
  const { map, flat } = useMap();
  return <div className="zoom" role="group" aria-label="Move the map">{([['plus', 'Zoom in', 'in'], ['minus', 'Zoom out', 'out'], ['turn', 'Rotate', 'turn'], ['home', 'Whole city', 'home']] as const).filter(b => !flat || b[2] !== 'turn').map(([i, t, v]) => <button key={v} aria-label={t} onClick={() => map.move(v)}><Icon name={i} /></button>)}</div>;
}
export const Facts = ({ rows }: { rows: [string, ReactNode][] }) => <dl className="facts">{rows.filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => <div key={k} style={{ display: 'contents' }}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;

/** Runs a request with one busy flag and one error text for a form. */
export function useRun() {
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const run = useCallback(async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); } }, []);
  return { busy, error, setError, run };
}
/** Asks again and again, never twice at the same time. A failed try keeps the last answer and says so. */
export function usePoll<T>(ask: () => Promise<T>, everyMs: number, keys: unknown[]) {
  const [data, setData] = useState<T | null>(null), [error, setError] = useState(''), latest = useRef(ask), round = useRef(0);
  latest.current = ask;
  const again = useCallback(async () => { const mine = ++round.current; try { const d = await latest.current(); if (mine === round.current) { setData(d); setError(''); } } catch (e) { if (mine === round.current) setError(errorText(e)); } }, []);
  useEffect(() => {
    let over = false, t: ReturnType<typeof setTimeout>;
    const go = async () => { if (!document.hidden) await again(); if (!over) t = setTimeout(() => void go(), everyMs); };
    void go(); const back = () => { if (!document.hidden) void again(); };
    document.addEventListener('visibilitychange', back);
    return () => { over = true; round.current++; clearTimeout(t); document.removeEventListener('visibilitychange', back); };
  }, [again, everyMs, ...keys]);
  return { data, setData, error, again };
}
export const minutes = (s: number) => (s < 90 ? '1 min' : `${Math.round(s / 60)} min`);
export const km = (m: number) => (m < 950 ? `${Math.max(10, Math.round(m / 10) * 10)} m` : `${(m / 1000).toFixed(1)} km`);
export const time = (iso?: string | null) => { if (!iso) return '--:--'; const d = new Date(iso); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
