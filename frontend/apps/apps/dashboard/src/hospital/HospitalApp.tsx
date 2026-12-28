import { AMBULANCE_LABEL, DOCUMENT_LABEL, errorText, GROUP_LABEL, hasConsent, TRANSFER_LABEL, URGENCY_LABEL, type Hospital, type Need, type NeedGroup, type Transfer, type Urgency } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent, type ReactNode, type UIEvent } from 'react';
import '../styles.css';
import './hospital.css';
import type { CityTrip } from '../model/engine';
import { care, time } from './care';
import { HospitalMap, type MapHandle } from './HospitalMap';
import { I, type HIcon } from './icons';
import { SendPatient } from './SendPatient';

const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
type Page = 'map' | 'patients' | 'send';
const who = (t: Transfer) => `${t.patient.name}, ${t.patient.age}`;
export const Urgent = ({ u }: { u: Urgency }) => <span className={`tag ${u}`}>{URGENCY_LABEL[u]}</span>;
const Status = ({ t }: { t: Transfer }) => <span className={`tag s-${t.status}`}>{TRANSFER_LABEL[t.status]}</span>;

/** The hospital side of the web dashboard. */
export function HospitalApp({ token, onSignOut }: { token: string; onSignOut(): void }) {
  const [me, setMe] = useState<{ hospital: Hospital; staffName: string } | null>(null), [incoming, setIncoming] = useState<Transfer[]>([]), [outgoing, setOutgoing] = useState<Transfer[]>([]), [chosen, setChosen] = useState(''), [page, setPage] = useState<Page>('map'), [draft, setDraft] = useState<Transfer>();
  const [view, setView] = useState<'3d' | 'top'>('3d'), [night, setNight] = useState(() => { try { const s = localStorage.getItem('raahi.night'); if (s) return s === '1'; } catch { /* ignore */ } return matchMedia('(prefers-color-scheme: dark)').matches; });
  const [error, setError] = useState(''), [toast, setToast] = useState(''), map = useRef<MapHandle>(null), root = useRef<HTMLDivElement>(null);
  const load = useCallback(async () => { try { const [m, l] = await Promise.all([care.me(), care.listTransfers()]); setMe(m); setIncoming(l.incoming); setOutgoing(l.outgoing); setError(''); } catch (e) { setError(errorText(e)); } }, []);
  useEffect(() => { care.setToken(token); void load(); const h = setInterval(() => void load(), 5000); return () => clearInterval(h); }, [load, token]);
  useEffect(() => { document.documentElement.style.colorScheme = night ? 'dark' : 'light'; try { localStorage.setItem('raahi.night', night ? '1' : '0'); } catch { /* ignore */ } }, [night]);
  useEffect(() => { if (!toast) return; const h = setTimeout(() => setToast(''), 4500); return () => clearTimeout(h); }, [toast]);

  const all = useMemo(() => [...incoming, ...outgoing.filter(o => o.status !== 'draft' && o.status !== 'done' && !incoming.some(i => i.id === o.id))], [incoming, outgoing]), current = all.find(t => t.id === chosen) ?? all[0], mine = !!current && current.from.id === me?.hospital.id;
  const trips = useMemo<CityTrip[]>(() => all.map(t => ({ id: t.id, line: t.geometry, at: t.position, to: t.to?.position ?? t.from.position, label: `${t.ambulance?.id ?? ''}, ${t.minutesLeft} min`, on: t.id === current?.id, urgent: t.patient.urgency === 'critical' })), [all, current?.id]);
  const pick = useCallback((id: string) => { setChosen(id); setPage('map'); }, []), show = (t: Transfer) => { if (t.status === 'draft') { setDraft(t); setPage('send'); } else { pick(t.id); if (t.position) map.current?.focus(t.position); } };
  const replace = (x: Transfer) => { const f = (l: Transfer[]) => l.map(y => (y.id === x.id ? x : y)); setIncoming(f); setOutgoing(l => (l.some(y => y.id === x.id) || x.from.id !== me?.hospital.id ? f(l) : [...l, x])); };
  const flip = async (t: Transfer, n: Need) => { replace({ ...t, needs: t.needs.map(x => (x.id === n.id ? { ...x, ready: !x.ready } : x)) }); try { replace(await care.setReady(t.id, n.id, !n.ready)); } catch (e) { replace(t); setToast(errorText(e)); } };
  const add = () => { setDraft(undefined); setPage('send'); };

  const ripple = (e: PointerEvent) => { if (calm || !(e.target as Element).closest('button') || !root.current) return; for (let n = 0; n < 2; n++) { const s = document.createElement('span'); s.className = 'fx'; s.style.left = `${e.clientX}px`; s.style.top = `${e.clientY}px`; root.current.append(s); setTimeout(() => s.remove(), 750); } };
  const tilt = (e: PointerEvent) => { if (calm || e.pointerType !== 'mouse') return; const c = (e.target as Element).closest<HTMLElement>('.col .card'); root.current?.querySelectorAll<HTMLElement>('.card[data-tilt]').forEach(o => { if (o !== c) { o.style.removeProperty('--rx'); o.style.removeProperty('--ry'); delete o.dataset.tilt; } }); if (!c) return; const r = c.getBoundingClientRect(), m = r.height > 330 ? 1.6 : 5; c.dataset.tilt = '1'; c.style.setProperty('--ry', `${((e.clientX - r.left) / r.width - 0.5) * m * 1.3}deg`); c.style.setProperty('--rx', `${(0.5 - (e.clientY - r.top) / r.height) * m}deg`); };

  return <div className="app hosp" ref={root} onPointerDown={ripple} onPointerMove={tilt}>
    <div className="stagebox"><HospitalMap ref={map} trips={trips} view={view} night={night} onPick={pick} /></div>
    <header className="head"><span className="mark"><img src="./logo.svg" alt="RAAHI" /></span><h1>{me?.hospital.name ?? 'RAAHI'}</h1>
      <div className="seg" role="group" aria-label="Map view">{([['3d', '3D', 'cube'], ['top', 'Top view', 'top']] as const).map(([v, t, i]) => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}><I name={i} />{t}</button>)}</div>
      <button className="round" aria-label={night ? 'Use day display' : 'Use night display'} onClick={() => setNight(!night)}><I name={night ? 'sun' : 'moon'} /></button>
      <span className="clock"><i className={error ? 'bad' : ''} /><b>{time(new Date().toISOString())}</b> {new Date().toLocaleDateString('en-IN', { weekday: 'short' })}</span>
      <button className="main next" onClick={add}>Send a patient</button></header>
    {error && <p className="banner" role="alert">{error} {me && 'Showing the last update.'}</p>}

    {page === 'map' && <div className="cols">
      <Column side="left">
        <Card name="Incoming" sub={`${incoming.length} on the way to you`} icon="ambulance"><div className="queue">{incoming.map(t => <button key={t.id} className="inc" aria-pressed={t.id === current?.id} onClick={() => show(t)}><span className="inrow"><b>{t.minutesLeft ? `${t.minutesLeft} min` : 'Here'}</b><Urgent u={t.patient.urgency} /></span><span>{who(t)}</span><span className="soft">{t.ambulance?.name}, from {t.from.name}</span></button>)}{!incoming.length && <p>Nothing incoming. Patients sent to you appear here.</p>}</div></Card>
        <Card name="Sent by you" sub="Leaving this hospital" icon="out"><div className="queue">{outgoing.filter(t => t.status !== 'done').map(t => <button key={t.id} className="inc" aria-pressed={t.id === current?.id} onClick={() => show(t)}><span className="inrow"><b>{who(t)}</b><Status t={t} /></span><span className="soft">{t.status === 'draft' ? (hasConsent(t) ? 'Ready to send' : 'Consent form missing') : `To ${t.to?.name}, arrives ${time(t.times.arrives)}`}</span></button>)}{!outgoing.length && <p>No one yet.</p>}</div></Card>
      </Column>
      <Column side="right">{current && <><section className="card review" aria-label="Selected ambulance"><TripPanel t={current} mine={mine} onToast={setToast} /></section>{current.needs.length > 0 && <Prepare t={current} mine={mine} onFlip={n => void flip(current, n)} />}</>}</Column>
      <div className="zoom" role="group" aria-label="Move the map">{([['plus', 'Zoom in', 'in'], ['minus', 'Zoom out', 'out'], ['turn', 'Rotate', 'turn'], ['home', 'Whole city', 'home']] as const).map(([i, t, v]) => <button key={v} aria-label={t} onClick={() => map.current?.move(v)}><I name={i} /></button>)}</div>
    </div>}
    {page === 'patients' && <div className="page card"><Patients incoming={incoming} outgoing={outgoing} onOpen={show} onAdd={add} /></div>}
    {page === 'send' && me && <div className="page card"><SendPatient key={draft?.id ?? 'new'} from={me.hospital} draft={draft} onChange={replace} onSent={t => { setToast(`Sent to ${t.to?.name}. ${t.ambulance?.driver} is coming.`); pick(t.id); void load(); }} /></div>}
    <nav className="dock" aria-label="Main">{([['map', 'Live map', 'cube'], ['patients', 'Patients', 'person'], ['send', 'Send a patient', 'plus']] as [Page, string, HIcon][]).map(([p, t, i]) => <button key={p} aria-current={page === p ? 'page' : undefined} aria-label={t} onClick={() => (p === 'send' ? add() : setPage(p))}><I name={i} /><span>{t}</span></button>)}<button aria-label="Sign out" onClick={onSignOut}><I name="out" /><span>Sign out</span></button></nav>
    {toast && <div className="toast" role="status">{toast}</div>}
  </div>;
}

function TripPanel({ t, mine, onToast }: { t: Transfer; mine: boolean; onToast(m: string): void }) {
  const [tab, setTab] = useState<'Patient' | 'Documents' | 'Driver'>('Patient'), p = t.patient, a = t.ambulance, adult = Number(p.age) >= 18, o2 = Number(p.oxygen), pulse = Number(p.pulse), sys = Number(p.bloodPressure.split('/')[0]);
  const read: [string, string, boolean][] = [[p.oxygen && `${p.oxygen}%`, 'Oxygen', !!o2 && o2 < 94], [p.pulse, 'Pulse', adult && !!pulse && (pulse > 100 || pulse < 50)], [p.bloodPressure, 'BP', adult && !!sys && (sys >= 140 || sys < 90)]];
  const ask = async () => { try { await care.askForDocument(t.id); onToast(`${t.from.name} has been asked`); } catch (e) { onToast(errorText(e)); } };
  const facts = (l: [string, string | undefined][]) => <dl className="facts">{l.map(([k, v]) => <div key={k} style={{ display: 'contents' }}><dt>{k}</dt><dd className={k === 'Allergies' && v && !/^none/i.test(v) ? 'alarm' : ''}>{v || 'Not added'}</dd></div>)}</dl>;
  return <>
    <div className="eta"><div><strong>{t.status === 'arrived' ? 'Here now' : `${t.minutesLeft} min`}</strong><span className="soft">{a?.name}, {t.kmLeft.toFixed(1)} km {mine ? `to ${t.to?.name}` : 'away'}</span></div>{t.status === 'on_way' && t.greenPath ? <span className="tag good">Green Path</span> : <Status t={t} />}</div>
    <ol className="times">{([[t.times.reachedPickup, 'At pickup'], [t.times.leftPickup, 'Left pickup'], [t.times.arrived ?? t.times.arrives, 'Arrives'], [t.times.leaves, 'Leaves, about']] as const).map(([v, l], i) => <li key={l} className={i === 2 ? 'due' : v && i < 2 ? 'past' : ''}><b>{time(v)}</b>{l}</li>)}</ol>
    <div className="inrow"><h2>{who(t)}</h2><Urgent u={p.urgency} /></div>
    <div className="seg tabs3" role="tablist">{(['Patient', 'Documents', 'Driver'] as const).map(x => <button key={x} role="tab" aria-selected={tab === x} aria-pressed={tab === x} onClick={() => setTab(x)}>{x}</button>)}</div>
    {tab === 'Patient' && <><p>{p.problem}</p><div className="reads">{read.map(([v, l, odd]) => <div key={l} className={odd ? 'odd' : ''}><b>{v || '--'}</b>{l}</div>)}</div>{facts([['Allergies', p.allergies], ['Blood group', p.bloodGroup], ['Conditions', p.conditions], ['Treatment given', p.treatmentGiven], ['Family contact', p.familyContact], ['Hospital ID', p.hospitalId]])}<p className="soft small">Entered by {t.from.name}</p></>}
    {tab === 'Documents' && <><ul className="docs">{t.documents.map(d => <li key={d.id}><span><b>{DOCUMENT_LABEL[d.kind]}</b><small>{d.addedBy}, {time(d.addedAt)}</small></span>{d.url ? <a className="plain btn" href={d.url} target="_blank" rel="noreferrer">Open</a> : <button className="plain" onClick={() => onToast('This document has no file to open')}>Open</button>}</li>)}</ul>{!mine && <button className="plain" onClick={() => void ask()}>Ask {t.from.name} for a document</button>}</>}
    {tab === 'Driver' && a && <>{facts([['Driver', a.driver], ['Paramedic', a.paramedic], ['Vehicle', a.name], ['Number plate', a.plate === 'Not added' ? '' : a.plate], ['Type', AMBULANCE_LABEL[a.type]], ['Phone', a.phone]])}{a.phone && <a className="main btn" href={`tel:${a.phone}`}>Call driver</a>}</>}
  </>;
}
function Prepare({ t, mine, onFlip }: { t: Transfer; mine: boolean; onFlip(n: Need): void }) {
  const n = t.needs.filter(x => x.ready).length;
  return <Card name={mine ? `${t.to?.name} is preparing` : 'Prepare'} sub={`${n} of ${t.needs.length} ready`} icon="list"><div className="track big"><i style={{ width: `${(n / t.needs.length) * 100}%` }} /></div>{(Object.keys(GROUP_LABEL) as NeedGroup[]).map(g => { const l = t.needs.filter(x => x.group === g); return l.length > 0 && <fieldset key={g} className="needs"><legend>{GROUP_LABEL[g]}</legend>{l.map(x => <label key={x.id}><input type="checkbox" checked={x.ready} disabled={mine} onChange={() => onFlip(x)} /><span><b>{x.label}</b>{x.note && <small>{x.note}</small>}</span></label>)}</fieldset>; })}</Card>;
}
function Patients({ incoming, outgoing, onOpen, onAdd }: { incoming: Transfer[]; outgoing: Transfer[]; onOpen(t: Transfer): void; onAdd(): void }) {
  const [q, setQ] = useState(''), rows = [...outgoing.map(t => ({ t, way: t.to ? `To ${t.to.name}` : 'Not sent yet' })), ...incoming.map(t => ({ t, way: `From ${t.from.name}` }))].filter(({ t }) => `${t.patient.name} ${t.patient.hospitalId}`.toLowerCase().includes(q.trim().toLowerCase()));
  return <div className="inner"><div className="inrow"><h2>Patients</h2><button className="main" onClick={onAdd}>Add a patient</button></div><p>Only hospital and clinic staff can add or change records.</p><label>Find a patient<input type="search" placeholder="Name or hospital ID" value={q} onChange={e => setQ(e.target.value)} /></label>
    <div className="tablebox"><table><thead><tr><th>Patient</th><th>Urgency</th><th>Moving</th><th>Status</th><th>Arrives</th><th><span className="vh">Open</span></th></tr></thead><tbody>{rows.map(({ t, way }) => <tr key={t.id}><td><b>{who(t)}</b><small>{t.patient.hospitalId || 'No hospital ID'}</small></td><td><Urgent u={t.patient.urgency} /></td><td>{way}</td><td><Status t={t} /></td><td>{time(t.times.arrives)}</td><td><button className="plain" aria-label={`Open ${t.patient.name}`} onClick={() => onOpen(t)}>{t.status === 'draft' ? 'Continue' : 'Open'}</button></td></tr>)}</tbody></table></div>{!rows.length && <p>No patient matches. Check the spelling, or add the patient.</p>}</div>;
}
function Column({ side, children }: { side: 'left' | 'right'; children: ReactNode }) {
  const lean = (e: UIEvent<HTMLDivElement>) => { const col = e.currentTarget; if (calm || col.scrollHeight <= col.clientHeight) return; col.querySelectorAll<HTMLElement>('.card').forEach(c => { const h = c.offsetHeight, t = c.offsetTop - col.scrollTop, m = h > 330 ? 7 : 38, a = Math.min(1, Math.max(0, -t / h)), b = Math.min(1, Math.max(0, (t + h - col.clientHeight) / h)); c.style.setProperty('--sx', `${a * m - b * m}deg`); c.style.setProperty('--sc', String(1 - Math.max(a, b) * (h > 330 ? 0.02 : 0.1))); c.style.transformOrigin = a > b ? '50% 100%' : '50% 0'; }); };
  return <div className={`col ${side}`} onScroll={lean}>{children}</div>;
}
function Card({ name, sub, icon, children }: { name: string; sub: string; icon: HIcon; children: ReactNode }) {
  const [on, setOn] = useState(true);
  return <section className="card" aria-label={name}><div className="cardhead"><span className="tile"><I name={icon} /></span><div><h2>{name}</h2><p>{sub}</p></div><button className="switch" role="switch" aria-checked={on} aria-label={`Show ${name.toLowerCase()}`} onClick={() => setOn(!on)}><i /></button></div>{on && children}</section>;
}
