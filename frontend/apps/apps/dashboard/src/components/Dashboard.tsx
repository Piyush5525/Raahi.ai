import { CATEGORY_LABEL, clock, errorText, ROAD_STATUSES, timeAgo, type Incident, type Session, type Signal } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent, type ReactNode, type UIEvent } from 'react';
import { api, MAPBOX_TOKEN } from '../config';
import { CameraTile } from './CameraTile';
import { CityStage, type StageHandle } from './CityStage';
import { Icon, StatusChip, type IconName } from './icons';
import { ActivityLog, SignalsPage } from './Pages';
import { ReviewPanel } from './ReviewPanel';

const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
type Page = 'map' | 'signals' | 'log';
const newest = (i: Incident) => i.evidence.reduce((a, e) => (e.at > a ? e.at : a), i.evidence[0]?.at ?? '');

export function Dashboard({ session, onSignOut }: { session: Session; onSignOut(): void }) {
  const [incidents, setIncidents] = useState<Incident[]>([]), [signals, setSignals] = useState<Signal[]>([]), [selected, setSelected] = useState('');
  const [page, setPage] = useState<Page>('map'), [view, setView] = useState<'3d' | 'top'>('3d'), [filter, setFilter] = useState<'all' | Incident['category']>('all');
  const [night, setNight] = useState(() => { try { const s = localStorage.getItem('raahi.night'); if (s) return s === '1'; } catch { /* ignore */ } return matchMedia('(prefers-color-scheme: dark)').matches; });
  const [toast, setToast] = useState(''), [syncError, setSyncError] = useState(''), [lastSync, setLastSync] = useState(0), [, tick] = useState(0), [deciding, setDeciding] = useState(false);
  const stage = useRef<StageHandle>(null), root = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try { const [i, s] = await Promise.all([api.listIncidents(), api.listSignals()]); setIncidents(i); setSignals(s); setSelected(c => (i.some(x => x.id === c) ? c : i[0]?.id ?? '')); setLastSync(Date.now()); setSyncError(''); }
    catch (e) { setSyncError(errorText(e)); }
  }, []);
  useEffect(() => { void load(); const t = setInterval(() => void load(), 10000), c = setInterval(() => tick(n => n + 1), 15000); return () => { clearInterval(t); clearInterval(c); }; }, [load]);
  useEffect(() => { document.documentElement.style.colorScheme = night ? 'dark' : 'light'; try { localStorage.setItem('raahi.night', night ? '1' : '0'); } catch { /* ignore */ } }, [night]);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(''), 4500); return () => clearTimeout(t); }, [toast]);

  const current = incidents.find(i => i.id === selected), waiting = incidents.filter(i => i.needsReview);
  const queue = useMemo(() => incidents.filter(i => filter === 'all' || i.category === filter).sort((a, b) => Number(b.needsReview) - Number(a.needsReview)), [incidents, filter]);
  const select = useCallback((id: string) => { setDeciding(false); setSelected(id); setPage('map'); }, []);
  const pick = (i: Incident) => { select(i.id); stage.current?.focusIncident(i); };
  const next = () => { const i = waiting[(waiting.findIndex(x => x.id === selected) + 1) % waiting.length]; if (i) { pick(i); setDeciding(true); } };
  const replace = (i: Incident, message: string) => { setIncidents(l => l.map(x => (x.id === i.id ? i : x))); setDeciding(false); setToast(message); };

  /* Click effect: two rings spread from the pointer. */
  const ripple = (e: PointerEvent) => {
    if (calm || !(e.target as Element).closest('button') || !root.current) return;
    for (let n = 0; n < 2; n++) { const s = document.createElement('span'); s.className = 'fx'; s.style.left = `${e.clientX}px`; s.style.top = `${e.clientY}px`; root.current.append(s); setTimeout(() => s.remove(), 750); }
  };
  /* Cards tilt a little towards the mouse. */
  const tilt = (e: PointerEvent) => {
    if (calm || e.pointerType !== 'mouse') return;
    const c = (e.target as Element).closest<HTMLElement>('.card');
    root.current?.querySelectorAll<HTMLElement>('.card[data-tilt]').forEach(o => { if (o !== c) { o.style.removeProperty('--rx'); o.style.removeProperty('--ry'); delete o.dataset.tilt; } });
    if (!c) return;
    const r = c.getBoundingClientRect(), m = r.height > 330 ? 1.6 : 5;
    c.dataset.tilt = '1'; c.style.setProperty('--ry', `${((e.clientX - r.left) / r.width - 0.5) * m * 1.3}deg`); c.style.setProperty('--rx', `${(0.5 - (e.clientY - r.top) / r.height) * m}deg`);
  };

  return <div className="app" ref={root} onPointerDown={ripple} onPointerMove={tilt}>
    <div className="stagebox"><CityStage ref={stage} token={MAPBOX_TOKEN} incidents={incidents} selected={selected} view={view} night={night} onSelect={select} hidden={page !== 'map'} /></div>
    <header className="head">
      <span className="mark"><img src="./logo.svg" alt="RAAHI" /></span><h1>Gurugram live</h1>
      <div className="seg" role="group" aria-label="Map view">{([['3d', '3D', 'cube'], ['top', 'Top view', 'top']] as const).map(([v, t, i]) => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}><Icon name={i} />{t}</button>)}</div>
      <button className="round" aria-label={night ? 'Use day display' : 'Use night display'} onClick={() => setNight(!night)}><Icon name={night ? 'sun' : 'moon'} /></button>
      <span className="clock"><i className={syncError ? 'bad' : ''} /><b>{clock()}</b> {new Date().toLocaleDateString('en-IN', { weekday: 'short' })}</span>
      <button className="main next" disabled={!waiting.length} onClick={next}>{waiting.length ? `Review next (${waiting.length})` : 'All reviewed'}</button>
    </header>
    {syncError && <p className="banner" role="alert">{syncError} {lastSync ? `Last updated ${clock(lastSync)}.` : ''}</p>}

    {page === 'map' ? <div className="cols">
      <Column side="left">
        <Card name="Cameras" sub="Pilot junctions" icon="camera"><div className="cams">{['IFF', 'RAJ', 'SUB', 'HER'].map(id => <CameraTile key={id} id={id} incidents={incidents} night={night} onOpen={() => stage.current?.focusJunction(id)} />)}</div></Card>
        <Card name="Review queue" sub={`${waiting.length} to review`} icon="list">
          <div className="pick">{([['all', 'All'], ['crash', 'Crash'], ['congestion', 'Traffic'], ['signal', 'Signal']] as const).map(([v, t]) => <button key={v} aria-pressed={filter === v} onClick={() => setFilter(v)}>{t}</button>)}</div>
          <div className="queue">{queue.map(i => <button key={i.id} className="inc" aria-pressed={i.id === selected} onClick={() => pick(i)}><b>{i.id}, {i.junction}</b><StatusChip status={i.status} text={i.needsReview ? `${i.status[0].toUpperCase() + i.status.slice(1)}, needs review` : undefined} /><span className="soft">{CATEGORY_LABEL[i.category]}, {i.direction.toLowerCase()}, {timeAgo(newest(i))}</span></button>)}{!queue.length && <p>{incidents.length ? 'Nothing here. Choose All to see every incident.' : 'No incidents right now.'}</p>}</div>
        </Card>
      </Column>
      <Column side="right">
        {current && <section className="card review" aria-label="Evidence and decision"><ReviewPanel key={current.id} incident={current} deciding={deciding} setDeciding={setDeciding} onSaved={replace} onConflict={async m => { await load(); setDeciding(false); setToast(m); }} /></section>}
        <Card name="Road status" sub="Current decisions" icon="road"><div className="bars">{ROAD_STATUSES.map(s => { const n = incidents.filter(i => i.status === s).length; return <div key={s}><StatusChip status={s} /><span className="track"><i className={s} style={{ width: `${(n / Math.max(1, incidents.length)) * 100}%` }} /></span><b>{n}</b></div>; })}</div></Card>
        <Card name="Sources" sub="Last update received" icon="feed"><Sources incidents={incidents} signals={signals} /></Card>
      </Column>
      <div className="zoom" role="group" aria-label="Move the map">{([['plus', 'Zoom in', 'in'], ['minus', 'Zoom out', 'out'], ['turn', 'Rotate', 'turn'], ['home', 'Whole city', 'home']] as const).map(([i, t, v]) => <button key={v} aria-label={t} onClick={() => stage.current?.move(v)}><Icon name={i} /></button>)}</div>
    </div> : <div className="page card">{page === 'signals' ? <SignalsPage signals={signals} onSaved={(s, m) => { setSignals(l => l.map(x => (x.id === s.id ? s : x))); setToast(m); }} /> : <ActivityLog incidents={incidents} />}</div>}

    <nav className="dock" aria-label="Main">{([['map', 'Live map', 'cube'], ['signals', 'Signals', 'signal'], ['log', 'Activity log', 'log']] as [Page, string, IconName][]).map(([p, t, i]) => <button key={p} aria-current={page === p ? 'page' : undefined} aria-label={t} onClick={() => setPage(p)}><Icon name={i} /><span>{t}</span></button>)}<button aria-label={`Sign out ${session.name}`} onClick={onSignOut}><Icon name="out" /><span>Sign out</span></button></nav>
    {toast && <div className="toast" role="status">{toast}</div>}
  </div>;
}

/** Cards lean back in 3D as they scroll past the edge of their column. */
function Column({ side, children }: { side: 'left' | 'right'; children: ReactNode }) {
  const lean = (e: UIEvent<HTMLDivElement>) => {
    const col = e.currentTarget;
    if (calm || col.scrollHeight <= col.clientHeight) return;
    col.querySelectorAll<HTMLElement>('.card').forEach(c => {
      const h = c.offsetHeight, t = c.offsetTop - col.scrollTop, m = h > 330 ? 9 : 38, a = Math.min(1, Math.max(0, -t / h)), b = Math.min(1, Math.max(0, (t + h - col.clientHeight) / h));
      c.style.setProperty('--sx', `${a * m - b * m}deg`); c.style.setProperty('--sc', String(1 - Math.max(a, b) * (h > 330 ? 0.02 : 0.1))); c.style.transformOrigin = a > b ? '50% 100%' : '50% 0';
    });
  };
  return <div className={`col ${side}`} onScroll={lean}>{children}</div>;
}
function Card({ name, sub, icon, children }: { name: string; sub: string; icon: IconName; children: ReactNode }) {
  const [on, setOn] = useState(true);
  return <section className="card" aria-label={name}><div className="cardhead"><span className="tile"><Icon name={icon} /></span><div><h2>{name}</h2><p>{sub}</p></div><button className="switch" role="switch" aria-checked={on} aria-label={`Show ${name.toLowerCase()}`} onClick={() => setOn(!on)}><i /></button></div>{on && children}</section>;
}
function Sources({ incidents, signals }: { incidents: Incident[]; signals: Signal[] }) {
  const last = (s: string) => { const t = incidents.flatMap(i => i.evidence.filter(e => e.source === s).map(e => e.at)).sort().at(-1); return t ? timeAgo(t) : 'None yet'; };
  return <dl className="facts"><dt>Driver reports</dt><dd>{last('App report')}</dd><dt>Authority notices</dt><dd>{last('Authority notice')}</dd><dt>Signals</dt><dd>{signals.filter(s => s.feedLive).length} of {signals.length} live</dd></dl>;
}
