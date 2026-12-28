import { clock, ROLE_LABEL, type Session } from '@raahi/shared';
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { server } from './config';
import { CityMap, MapContext, type MapHandle } from './components/CityMap';
import { Broken } from './components/Broken';
import { Dashboard } from './components/Dashboard';
import { Icon, type IconName } from './components/icons';
import { Login } from './components/Login';
import { ActivityLog } from './components/Pages';
import { ripple, tilt, ToastContext } from './components/ui';
import { TransferList, TransfersPage } from './hospital/HospitalApp';
import { SendPatient } from './hospital/SendPatient';
import { EMPTY, type Scene } from './model/engine';
import { AlertsPage } from './pages/AlertsPage';
import { DriverPage } from './pages/DriverPage';
import { ReportPage } from './pages/ReportPage';

const MapPage = lazy(() => import('./pages/MapPage').then(m => ({ default: m.MapPage })));
type Account = NonNullable<Session['account']>;
interface Page { id: string; name: string; icon: IconName; show(role: Account): ReactNode }
const PAGE: Record<string, Page> = {
  transfers: { id: 'transfers', name: 'Live map', icon: 'cube', show: r => <TransfersPage role={r} /> },
  list: { id: 'patients', name: 'Transfers', icon: 'list', show: r => <TransferList role={r} /> },
  send: { id: 'send', name: 'Send a patient', icon: 'plus', show: () => <SendPatient /> },
  drive: { id: 'job', name: 'My job', icon: 'ambulance', show: () => <DriverPage /> },
  alerts: { id: 'alerts', name: 'Emergencies', icon: 'bell', show: () => <AlertsPage /> },
  roads: { id: 'roads', name: 'Road reports', icon: 'road', show: () => <Dashboard /> },
  report: { id: 'report', name: 'Report a problem', icon: 'plus', show: r => <ReportPage role={r} /> },
  log: { id: 'log', name: 'Activity log', icon: 'log', show: () => <ActivityLog /> },
  map: { id: 'map', name: 'Routes and traffic', icon: 'route', show: r => <MapPage role={r} /> },
};
/** What each account can open. The server checks every request again. */
const PAGES: Record<Account, Page[]> = {
  sending_hospital: [PAGE.transfers, PAGE.list, PAGE.send, PAGE.map], receiving_hospital: [PAGE.transfers, PAGE.list, PAGE.map], ambulance_service: [PAGE.transfers, PAGE.list, PAGE.map],
  driver: [PAGE.drive, PAGE.report], operator: [PAGE.roads, PAGE.report, PAGE.log, PAGE.map], authority: [PAGE.alerts, PAGE.roads, PAGE.report, PAGE.map],
};

const KEY = 'raahi.session';
const isSession = (s: unknown): s is Session => !!s && typeof (s as Session).token === 'string' && String((s as Session).account) in PAGES;
const load = (): Session | null => { try { const s: unknown = JSON.parse(sessionStorage.getItem(KEY) ?? 'null'); return isSession(s) ? s : null; } catch { return null; } };
/** The older pages on this server read their own names, so one sign-in opens them too. */
const OLDER = ['raahi.gurugram', 'raahi_transfer_session'];
const save = (s: Session | null) => { try { const old = s && JSON.stringify({ token: s.token, role: s.account, username: s.name }); if (s) sessionStorage.setItem(KEY, JSON.stringify(s)); else sessionStorage.removeItem(KEY); for (const k of OLDER) if (old) sessionStorage.setItem(k, old); else sessionStorage.removeItem(k); } catch { /* private window */ } };

export function App() {
  const [session, setSession] = useState<Session | null>(() => { const s = load(); server.setToken(s?.token ?? null); return s; }), [note, setNote] = useState('');
  const leave = useCallback((why = '') => { save(null); server.setToken(null); setNote(why); setSession(null); location.hash = ''; }, []);
  useEffect(() => { server.onExpired = () => leave('Your sign-in has ended. Sign in again.'); }, [leave]);
  if (!session) return <Login note={note} onDone={s => { server.setToken(s.token); save(s); setNote(''); setSession(s); }} />;
  return <Signed key={session.token} session={session} onSignOut={() => leave()} />;
}

const place = () => location.hash.replace(/^#\/?/, '').split('/')[0];
function Signed({ session, onSignOut }: { session: Session; onSignOut(): void }) {
  const role = session.account!, pages = PAGES[role], [at, setAt] = useState(place), page = pages.find(p => p.id === at) ?? pages[0];
  const [view, setView] = useState<'3d' | 'top'>('3d'), [flat, setFlat] = useState(false), [scene, setScene] = useState<Partial<Scene>>(EMPTY), [toast, setToast] = useState(''), [, tick] = useState(0);
  const [night, setNight] = useState(() => { try { const s = localStorage.getItem('raahi.night'); if (s) return s === '1'; } catch { /* ignore */ } return matchMedia('(prefers-color-scheme: dark)').matches; });
  const [online, setOnline] = useState(navigator.onLine), handle = useRef<MapHandle>(null), root = useRef<HTMLDivElement>(null);
  useEffect(() => { const f = () => setAt(place()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  useEffect(() => { document.title = `${page.name} · RAAHI`; }, [page]);
  useEffect(() => { document.documentElement.style.colorScheme = night ? 'dark' : 'light'; try { localStorage.setItem('raahi.night', night ? '1' : '0'); } catch { /* ignore */ } }, [night]);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(''), 5000); return () => clearTimeout(t); }, [toast]);
  useEffect(() => { const t = setInterval(() => tick(n => n + 1), 15000), f = () => setOnline(navigator.onLine); addEventListener('online', f); addEventListener('offline', f); return () => { clearInterval(t); removeEventListener('online', f); removeEventListener('offline', f); }; }, []);
  const map = useMemo(() => ({ setScene, flat, map: { focus: (p, z) => handle.current?.focus(p, z), fit: p => handle.current?.fit(p), move: m => handle.current?.move(m), coverage: l => handle.current?.coverage(l) ?? null } as MapHandle }), [flat]);

  return <MapContext.Provider value={map}><ToastContext.Provider value={setToast}><div className="app hosp" ref={root} onPointerDown={e => ripple(root.current)(e)} onPointerMove={e => tilt(root.current)(e)}>
    <div className="stagebox"><CityMap ref={handle} scene={scene} view={view} night={night} plain={role === 'driver'} onFlat={setFlat} /></div>
    <header className="head"><span className="mark"><img src="./logo.svg" alt="RAAHI" /></span><h1>{page.name}</h1>
      {!flat && <div className="seg" role="group" aria-label="Map view">{([['3d', '3D', 'cube'], ['top', '2D', 'top']] as const).map(([v, t, i]) => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}><Icon name={i} />{t}</button>)}</div>}
      <button className="round" aria-label={night ? 'Use day display' : 'Use night display'} onClick={() => setNight(!night)}><Icon name={night ? 'sun' : 'moon'} /></button>
      <span className="clock"><i className={online ? '' : 'bad'} /><b>{clock()}</b> {new Date().toLocaleDateString('en-IN', { weekday: 'short' })}</span>
      <span className="clock who"><Icon name="person" /><b>{session.name}</b><span>{ROLE_LABEL[role]}</span></span></header>
    {!online && <p className="banner" role="alert">No internet. Showing the last update.</p>}
    <Suspense fallback={<p className="mapnote" role="status">Loading</p>}><main key={page.id}><Broken>{page.show(role)}</Broken></main></Suspense>
    <nav className="dock" aria-label="Main">{pages.map(p => <button key={p.id} aria-current={p === page ? 'page' : undefined} aria-label={p.name} onClick={() => { location.hash = `/${p.id}`; }}><Icon name={p.icon} /><span>{p.name}</span></button>)}<button aria-label={`Sign out ${session.name}`} onClick={onSignOut}><Icon name="out" /><span>Sign out</span></button></nav>
    {toast && <div className="toast" role="status">{toast}</div>}
  </div></ToastContext.Provider></MapContext.Provider>;
}
