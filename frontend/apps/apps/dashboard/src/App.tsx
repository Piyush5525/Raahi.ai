import { sessionOf, type Session } from '@raahi/shared';
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { server, SIMULATOR } from './config';
import { CityMap, LAYERS, MapContext, missing, useMapConfig, type MapHandle, type MapState } from './components/CityMap';
import { Broken } from './components/Broken';
import type { IconName } from './components/icons';
import { Login } from './components/Login';
import { ShellContext, type Action, type ShellState } from './components/shell';
import { TabBar } from './components/TabBar';
import { TopBar } from './components/TopBar';
import { SignOutContext, ToastContext } from './components/ui';
import { TransfersPage } from './hospital/live/TransfersPage';
import { TransferList } from './hospital/TransferList';
import { SendPatient } from './hospital/SendPatient';
import { EMPTY, MAP_NAME, type Layer, type Layers, type MapKind, type Scene, type TrafficState } from './model/engine';
import { AccountPage } from './pages/AccountPage';
import { AlertsPage } from './pages/AlertsPage';
import { CapacityPage } from './pages/CapacityPage';
import { DriverPage } from './pages/DriverPage';
import { FleetPage } from './pages/FleetPage';
import { JourneysPage } from './pages/JourneysPage';
import { OverviewPage } from './pages/OverviewPage';
import { ReportPage } from './pages/ReportPage';
import { SimulatorDoor } from './pages/SimulatorDoor';
import { SourcesPage } from './pages/SourcesPage';
import { PracticePage } from './driver/PracticePage';
import { useWords } from './language/driver';
import { LiveProvider } from './live';
import { ShareProvider } from './share';
import { GatesPage } from './traffic/GatesPage';
import { ReportWatch } from './traffic/ReportWatch';
import { ActivityLog } from './traffic/ActivityLog';
import { RoadsPage } from './traffic/RoadsPage';

const MapPage = lazy(() => import('./pages/MapPage').then(m => ({ default: m.MapPage })));
type Account = NonNullable<Session['account']>;
const SimulationPage = lazy(() => import('./pages/Simulation').then(m => ({ default: m.SimulationPage })));
interface Page { id: string; name: string; /** For the dock, where there is little room. */ short: string; icon: IconName; show(role: Account, name: string): ReactNode }
const PAGE: Record<string, Page> = {
  transfers: { id: 'transfers', name: 'Live map', short: 'Live map', icon: 'cube', show: r => <TransfersPage role={r} /> },
  list: { id: 'patients', name: 'Transfers', short: 'Transfers', icon: 'list', show: r => <TransferList role={r} /> },
  patients: { id: 'patients', name: 'Patients', short: 'Patients', icon: 'person', show: r => <TransferList role={r} /> },
  send: { id: 'send', name: 'Send a patient', short: 'Send', icon: 'plus', show: () => <SendPatient /> },
  drive: { id: 'job', name: 'My job', short: 'My job', icon: 'ambulance', show: () => <DriverPage /> },
  alerts: { id: 'alerts', name: 'Emergencies', short: 'Alerts', icon: 'bell', show: () => <AlertsPage /> },
  roads: { id: 'roads', name: 'Road reports', short: 'Live map', icon: 'cube', show: () => <RoadsPage /> },
  report: { id: 'report', name: 'Report incident', short: 'Add report', icon: 'plus', show: r => <ReportPage role={r} /> },
  log: { id: 'log', name: 'Activity log', short: 'Log', icon: 'log', show: () => <ActivityLog /> },
  overview: { id: 'overview', name: 'Overview', short: 'Overview', icon: 'chart', show: r => <OverviewPage role={r} /> },
  fleet: { id: 'ambulances', name: 'Ambulances', short: 'Fleet', icon: 'ambulance', show: () => <FleetPage /> },
  beds: { id: 'capacity', name: 'Hospital capacity', short: 'Capacity', icon: 'bed', show: () => <CapacityPage /> },
  account: { id: 'account', name: 'My account', short: 'Account', icon: 'person', show: (r, name) => <AccountPage role={r} name={name} /> },
  sources: { id: 'sources', name: 'Data sources', short: 'Sources', icon: 'feed', show: r => <SourcesPage role={r} /> },
  journeys: { id: 'journeys', name: 'Test journeys', short: 'Journeys', icon: 'route', show: () => <JourneysPage /> },
  sim: { id: 'simulation', name: 'Simulation', short: 'Simulation', icon: 'flask', show: () => <SimulationPage /> },
  practice: { id: 'practice', name: 'Practice drive', short: 'Practice', icon: 'route', show: () => <PracticePage /> },
  gates: { id: 'gates', name: 'Gates', short: 'Gates', icon: 'gate', show: () => <GatesPage /> },
  door: { id: 'simulation', name: 'Simulation', short: 'Simulate', icon: 'flask', show: () => <SimulatorDoor /> },
  map: { id: 'map', name: 'Routes and traffic', short: 'Routes', icon: 'route', show: r => <MapPage role={r} /> },
};
/** What each account can open. The server checks every request again. */
const PAGES: Record<Account, Page[]> = {
  sending_hospital: [PAGE.transfers, PAGE.patients, PAGE.send, PAGE.map, PAGE.overview, PAGE.account], receiving_hospital: [PAGE.transfers, PAGE.patients, PAGE.beds, PAGE.map, PAGE.overview, PAGE.account],
  ambulance_service: [PAGE.transfers, PAGE.list, PAGE.fleet, PAGE.map, PAGE.door, PAGE.overview, PAGE.account], driver: [PAGE.drive, PAGE.report, PAGE.account],
  operator: [PAGE.roads, PAGE.report, PAGE.gates, PAGE.map, PAGE.door, PAGE.log, PAGE.overview, PAGE.account], authority: [PAGE.alerts, PAGE.roads, PAGE.report, PAGE.gates, PAGE.map, PAGE.door, PAGE.overview, PAGE.account],
};

const KEY = 'raahi.session';
const isSession = (s: unknown): s is Session => !!s && typeof (s as Session).token === 'string' && String((s as Session).account) in PAGES;
const load = (): Session | null => { try { const s: unknown = JSON.parse(sessionStorage.getItem(KEY) ?? 'null'); return isSession(s) ? s : null; } catch { return null; } };
const save = (s: Session | null) => { try { if (s) sessionStorage.setItem(KEY, JSON.stringify(s)); else sessionStorage.removeItem(KEY); } catch { /* private window */ } };

/** What goes on while a person moves between the pages: the messages of the server, and for a driver the sharing of the place. */
const Around = ({ role, usable, children }: { role: Account; /** Real positions may be shared here. */ usable: boolean; children: ReactNode }) => (
  <LiveProvider role={SIMULATOR ? 'operator' : role}>
    {role === 'driver' ? <ShareProvider usable={usable}>{children}</ShareProvider> : children}
    {!SIMULATOR && (role === 'operator' || role === 'authority') && <ReportWatch />}
  </LiveProvider>
);
/** On the simulator: the pass from RAAHI, taken out of the address at once. */
const pass = (() => { const t = SIMULATOR ? /^#ticket=([\w.]+)$/.exec(location.hash)?.[1] ?? '' : ''; if (t) history.replaceState(null, '', location.pathname); return t; })();
export function App() {
  const [session, setSession] = useState<Session | null>(() => { const s = load(); server.setToken(s?.token ?? null); return s; }), [note, setNote] = useState(''), [entering, setEntering] = useState(!!pass);
  const leave = useCallback((why = '') => { save(null); server.setToken(null); setNote(why); setSession(null); location.hash = ''; }, []);
  useEffect(() => { server.onExpired = () => leave('Your sign-in has ended. Sign in again.'); }, [leave]);
  const enter = useCallback((s: Session) => { server.setToken(s.token); save(s); setNote(''); setSession(s); }, []), tried = useRef(false);
  useEffect(() => {
    if (!pass || tried.current) return;
    tried.current = true;
    server.enterSimulator(pass).then(r => enter(sessionOf(r))).catch(() => setNote('Please sign in once more.')).finally(() => setEntering(false));
  }, [enter]);
  if (entering) return <p className="mapnote" role="status">Opening the simulation</p>;
  if (!session) return <Login note={note} onDone={enter} />;
  return <Signed key={session.token} session={session} onSignOut={() => leave()} />;
}

/** These pages compare ways between two places: Google and Mapbox know the live traffic there. */
const TOOLS = ['map', 'journeys'];
/** These pages show what happens now, a drive, or a place: on the 3D city unless the person has chosen another map. All other pages leave the map as it is. */
const LIVE = ['transfers', 'roads', 'job', 'practice', 'report', 'gates', 'simulation', 'alerts'];
/** These pages are sheets over a calm background: there is no map to use on them. */
const SHEETS = ['patients', 'send', 'capacity', 'ambulances', 'overview', 'account', 'sources', 'log'];
type Group = 'live' | 'tools';
const KINDS: Record<Group, MapKind[]> = { live: ['city', 'mapbox', 'google', 'osm', 'cesium'], tools: ['google', 'mapbox', 'city', 'osm', 'cesium'] };
/** Three: the 3D city became the first map, so a choice from before that is not used. */
const keyOf = (group: Group, role: string) => `raahi.map3.${group === 'live' ? 'live' : role === 'driver' ? 'driver' : 'desk'}`;
/** The map that this kind of user chose last on this device, and before anybody has chosen the 3D city, or Google Maps where ways are compared. */
const kept = (group: Group, role: string): MapKind => {
  try { const k = localStorage.getItem(keyOf(group, role)) as MapKind | null; if (k && k in MAP_NAME && KINDS[group].includes(k)) return k; } catch { /* private window */ }
  return group === 'live' ? 'city' : 'google';
};
/** What stands beside the logo for people who do not work for one hospital. */
const TITLE: Partial<Record<Account, string>> = { ambulance_service: 'Ambulance service', operator: 'Gurugram live', authority: 'Gurugram live', driver: 'My ambulance' };
const TITLE_HI = 'मेरी एम्बुलेंस';
const place = () => location.hash.replace(/^#\/?/, '').split('/')[0];
function Signed({ session, onSignOut }: { session: Session; onSignOut(): void }) {
  const [config, asked] = useMapConfig(), role = session.account!, practice = role === 'driver' && config?.mode === 'demo', own = SIMULATOR ? [PAGE.sim] : practice ? [PAGE.drive, PAGE.practice, PAGE.report, PAGE.account] : PAGES[role], { t, lang } = useWords(), pages = role === 'driver' ? own.map(p => (t.tabs[p.id] ? { ...p, name: t.tabs[p.id][0], short: t.tabs[p.id][1] } : p)) : own, [at, setAt] = useState(place), page = SIMULATOR ? PAGE.sim : at === PAGE.sim.id && config?.mode === 'demo' ? PAGE.sim : pages.find(p => p.id === at) ?? (at === PAGE.sources.id ? PAGE.sources : at === PAGE.journeys.id && ['driver', 'operator', 'ambulance_service'].includes(role) ? PAGE.journeys : pages[0]);
  const [views, setViews] = useState<{ osm: '3d' | 'top'; rest: '3d' | 'top' }>({ osm: SIMULATOR ? '3d' : 'top', rest: '3d' }), [scene, setScene] = useState<Partial<Scene>>(EMPTY), [toast, setToast] = useState(''), [, tick] = useState(0);
  const [night, setNight] = useState(() => { try { const s = localStorage.getItem('raahi.night'); if (s) return s === '1'; } catch { /* ignore */ } return matchMedia('(prefers-color-scheme: dark)').matches; });
  const [online, setOnline] = useState(navigator.onLine), handle = useRef<MapHandle>(null);
  useEffect(() => { const f = () => setAt(place()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  useEffect(() => { document.documentElement.lang = role === 'driver' ? lang : 'en'; return () => { document.documentElement.lang = 'en'; }; }, [role, lang]);
  useEffect(() => { document.title = `${page.name} · RAAHI`; }, [page]);
  useEffect(() => { document.documentElement.style.colorScheme = night ? 'dark' : 'light'; try { localStorage.setItem('raahi.night', night ? '1' : '0'); } catch { /* ignore */ } }, [night]);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(''), 5000); return () => clearTimeout(t); }, [toast]);
  useEffect(() => { const t = setInterval(() => tick(n => n + 1), 15000), f = () => setOnline(navigator.onLine); addEventListener('online', f); addEventListener('offline', f); return () => { clearInterval(t); removeEventListener('online', f); removeEventListener('offline', f); }; }, []);
  const why = useMemo(() => missing(config, asked), [config, asked]), [group, setGroup] = useState<Group>(() => (TOOLS.includes(page.id) ? 'tools' : 'live')), [choice, setChoice] = useState<Record<Group, MapKind>>(() => ({ live: kept('live', role), tools: kept('tools', role) })), wanted = choice[group], [failed, setFailed] = useState(''), [stand, setStand] = useState(false), [layers, setLayers] = useState<Layers>(LAYERS), [traffic, setTraffic] = useState<TrafficState>({ state: 'loading', at: 0 }), [focused, setFocused] = useState(false);
  // whether a map service may be used comes from the server a moment later: until then nothing is drawn in its place
  const waiting = wanted !== 'osm' && wanted !== 'city' && !asked, second = wanted === 'google' && !why.mapbox && !waiting, kind: MapKind = failed ? 'osm' : second && (stand || why.google) ? 'mapbox' : why[wanted] && !waiting ? 'osm' : wanted, which = kind === 'osm' ? 'osm' as const : 'rest' as const, view = views[which], setView = (v: '3d' | 'top') => setViews(o => ({ ...o, [which]: v }));
  // when Google does not load, Mapbox takes its place, which has live traffic too; our own map is the last one
  const onFail = useCallback((text: string) => { if (kind === 'google' && second) { setStand(true); setToast('Google Maps did not load. Mapbox is shown.'); } else setFailed(text); }, [kind, second]);
  const choose = useCallback((k: MapKind) => { setFailed(''); setStand(false); setTraffic({ state: 'loading', at: 0 }); setChoice(o => ({ ...o, [group]: k })); try { localStorage.setItem(keyOf(group, role), k); } catch { /* private window */ } }, [role, group]);
  const next: Group = TOOLS.includes(page.id) ? 'tools' : LIVE.includes(page.id) ? 'live' : group;
  useEffect(() => { if (next !== group) { setFailed(''); setTraffic({ state: 'loading', at: 0 }); setGroup(next); } }, [next, group]);
  const steer = useMemo<MapHandle>(() => ({ focus: (p, z) => handle.current?.focus(p, z), fit: p => handle.current?.fit(p), move: m => handle.current?.move(m), coverage: l => handle.current?.coverage(l) ?? null, recenter: () => handle.current?.recenter(), settle: () => handle.current?.settle(), follow: id => handle.current?.follow(id) }), []);
  useEffect(() => steer.settle(), [focused, steer]);
  const map = useMemo<MapState>(() => ({ setScene, map: steer, kind, choose, failed, kinds: KINDS[group], why, layers, setLayer: (l: Layer, on: boolean) => setLayers(o => ({ ...o, [l]: on })), traffic, config, focused, setFocused }), [steer, kind, choose, failed, group, why, layers, traffic, config, focused]);
  useEffect(() => { setFocused(false); setFollow(false); setQuery(''); }, [page.id]);
  const [hospital, setHospital] = useState(''), [follow, setFollow] = useState(false), [canFollow, setCanFollow] = useState(false), [query, setQuery] = useState(''), [action, setAction] = useState<Action | null>(null);
  useEffect(() => { if (role === 'sending_hospital' || role === 'receiving_hospital') server.me().then(m => setHospital(m.hospital?.name ?? '')).catch(() => {}); }, [role]);
  const shell = useMemo<ShellState>(() => ({ night, view, setView, hospital, follow, setFollow, canFollow, setCanFollow, query, setQuery, action, setAction }), [night, view, which, hospital, follow, canFollow, query, action]);
  const title = SIMULATOR ? 'Simulation' : hospital || (role === 'driver' && lang === 'hi' ? TITLE_HI : TITLE[role]) || 'RAAHI';
  const live = page.id === PAGE.transfers.id, sheet = SHEETS.includes(page.id);

  return (
    <SignOutContext.Provider value={onSignOut}><MapContext.Provider value={map}><ShellContext.Provider value={shell}><ToastContext.Provider value={setToast}>
      <div className={`app hosp ui${focused ? ' focused' : ''}`} data-page={page.id} data-sheet={sheet || undefined}>
        <div className="stagebox" inert={sheet}>{!waiting && <CityMap ref={handle} kind={kind} scene={scene} layers={layers} view={view} night={night} config={config} onFail={onFail} onTraffic={setTraffic} />}</div>
        {sheet && <div className="tabback" aria-hidden="true" />}
        {kind === 'city' && !sheet && <p className="mapcredit">© OpenStreetMap contributors<span>. Buildings and trees are decoration.</span></p>}
        <TopBar title={title} online={online} view={view} onView={setView} onNight={() => setNight(!night)} live={live} sheet={sheet} find={live ? 'Find a transfer or ambulance' : page.id === PAGE.roads.id ? 'Find a road or a place' : undefined} onSend={role === 'sending_hospital' && page.id !== PAGE.send.id ? () => { location.hash = `/${PAGE.send.id}`; } : undefined} />
        {failed && !sheet && <p className="banner" role="alert">{failed} OpenStreetMap is shown instead, without traffic. <button className="link" onClick={() => choose(wanted)}>Try again</button></p>}
        {SIMULATOR && <p className="simonly" role="status">SIMULATION ONLY</p>}
        {config?.mode === 'demo' && <p className="demo" role="status">DEMO SERVER<span>: ambulances, beds and patients are made up</span></p>}
        {!online && <p className="banner" role="alert">No internet. What you see may be out of date.</p>}
        <Around role={role} usable={asked && config?.mode !== 'demo'}><Suspense fallback={<p className="mapnote" role="status">Loading</p>}><main key={page.id}><Broken>{page.show(role, session.name)}</Broken></main></Suspense></Around>
        <TabBar role={role} tabs={pages} current={page.id} user={session.name} onOpen={id => { location.hash = `/${id}`; }} onSignOut={onSignOut} />
        {toast && <div className="toast" role="status">{toast}</div>}
      </div>
    </ToastContext.Provider></ShellContext.Provider></MapContext.Provider></SignOutContext.Provider>
  );
}
