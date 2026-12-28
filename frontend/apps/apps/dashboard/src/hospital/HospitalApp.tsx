import type { Raw } from '@raahi/shared';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { ago, Card, Cols, Column, Facts, km, minutes, time, usePoll, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import { AGE, HELP, KIT, NEED, PRIORITY, running, stage, STEP, TYPE, useCases, useLines, type Case } from './care';
import './hospital.css';

const Urgent = ({ c }: { c: Case }) => (c.priority ? <span className={`tag ${c.priority}`}>{PRIORITY[c.priority]}</span> : null);
const Status = ({ c }: { c: Case }) => { const [text, look] = stage(c); return <span className={`tag s-${look} ${look === 'critical' ? 'critical' : ''}`}>{text}</span>; };
const needs = (c: Case) => (c.needs ?? []).map(n => (n === 'other' ? c.other_need || 'Other' : NEED[n])).join(', ') || 'Nothing special';
const waitsForMe: Record<string, string> = { answer_referral: 'Answer this request', assign_ambulance: 'Choose an ambulance', answer_help: 'The driver asks for help', free_ambulance: 'Free the ambulance', choose_another_hospital: 'Choose another hospital', confirm_received: 'Confirm that the patient is here', get_ready: 'Get ready', check_not_arrived: 'The hospital says the patient is not there' };
const chosenKey = 'raahi.chosen';

/** The live map of transfers, for both hospital roles and for the ambulance service. */
export function TransfersPage({ role }: { role: string }) {
  const { cases, error, live, replace } = useCases(), { map } = useMap(), [chosen, setChosen] = useState(() => { try { return sessionStorage.getItem(chosenKey) ?? ''; } catch { return ''; } });
  const open = useMemo(() => (cases ?? []).filter(running).sort((a, b) => Number(!!b.next_action) - Number(!!a.next_action)), [cases]), current = open.find(c => c.id === chosen) ?? open[0], lines = useLines(open);
  const fleet = usePoll(() => (role === 'ambulance_service' ? server.fleet() : Promise.resolve([])), 10000, [role]);
  const pick = (id: string) => { setChosen(id); try { sessionStorage.setItem(chosenKey, id); } catch { /* private window */ } };
  useScene(useMemo(() => ({
    hospitals: [...new Map(open.flatMap(c => [c.sending_hospital, c.receiving_hospital]).filter(h => !!h).map(h => [h.id, h])).values()].map(h => ({ id: h.id, name: h.name, at: [h.lon, h.lat] as [number, number], tone: h.id === current?.sending_hospital?.id ? 'from' as const : h.id === current?.receiving_hospital?.id ? 'to' as const : 'plain' as const })),
    trips: [...open.filter(c => c.ambulance && c.receiving_hospital).map(c => ({ id: c.id, line: lines[c.id] ?? [], at: c.position ? [c.position.lon, c.position.lat] as [number, number] : null, to: (c.driver_step && !['accepted', 'started'].includes(c.driver_step) ? [c.receiving_hospital!.lon, c.receiving_hospital!.lat] : [c.sending_hospital!.lon, c.sending_hospital!.lat]) as [number, number], label: `${c.ambulance!.id}, ${c.patient_code}`, on: c.id === current?.id, urgent: c.priority === 'critical' })),
      ...(fleet.data ?? []).filter(a => a.free && a.lat !== null && a.lon !== null && a.tracking?.state !== 'off').map(a => ({ id: `free-${a.id}`, line: [], at: [a.lon!, a.lat!] as [number, number], to: [a.lon!, a.lat!] as [number, number], label: `${a.id}, free, ${where(a)}`, on: false, urgent: false }))],
    onPick: (kind: string, id: string) => { if (kind === 'trip' && !id.startsWith('free-')) pick(id); },
  }), [open, current?.id, lines, fleet.data]));
  useEffect(() => { if (current) map.fit([current.sending_hospital, current.receiving_hospital, current.position].filter(p => !!p).map(p => [p.lon, p.lat])); }, [current?.id, current?.receiving_hospital?.id, map]);
  const show = (c: Case) => { if (c.id === current?.id && c.position) map.focus([c.position.lon, c.position.lat], 14.5); else pick(c.id); };
  const list = role === 'sending_hospital' ? ['Sent by you', 'Leaving this hospital'] : role === 'receiving_hospital' ? ['Incoming', 'On the way to you'] : ['Transfers', 'Running now'];

  return <>
    {error && <p className="banner" role="alert">{error}{cases && ' Showing the last update.'}</p>}
    {!error && cases && !live && <p className="banner" role="status">Live updates are reconnecting. The list still refreshes every 15 seconds.</p>}
    <Cols title={cases ? (open.length ? `${open.length} transfer${open.length === 1 ? '' : 's'} running` : 'No transfer running') : 'Transfers'}>
      <Column side="left"><Card name={list[0]} sub={cases ? (open.length ? `${open.length} running` : list[1] === 'Running now' ? 'None running' : 'None now') : error ? 'Not available' : 'Loading'} icon="ambulance"><div className="queue">
        {open.map(c => <button key={c.id} className="inc" aria-pressed={c.id === current?.id} onClick={() => show(c)}><span className="inrow"><b>{c.patient_code}</b><Urgent c={c} /></span><Status c={c} /><span className="soft">{role === 'sending_hospital' ? `To ${c.receiving_hospital?.name}` : role === 'receiving_hospital' ? `From ${c.sending_hospital?.name}` : `${c.sending_hospital?.name} to ${c.receiving_hospital?.name}`}{c.eta && `, ${Math.round(c.eta.minutes)} min`}</span>{c.next_action && waitsForMe[c.next_action] && <span className="due small">{waitsForMe[c.next_action]}</span>}</button>)}
        {cases && !open.length && <p>{role === 'receiving_hospital' ? 'Nothing incoming. Patients sent to you appear here.' : role === 'sending_hospital' ? 'No transfer is running. Choose “Send a patient” to start one.' : 'No transfer is running.'}</p>}{!cases && !error && <p role="status">Loading</p>}</div></Card>
        {role === 'ambulance_service' && <Card name="Ambulances" sub={fleet.data ? (fleet.data.length ? `${fleet.data.filter(a => a.free).length} of ${fleet.data.length} free` : 'None registered') : fleet.error ? 'Not available' : 'Loading'} icon="list"><ul className="docs">{(fleet.data ?? []).map(a => <li key={a.id}><span><b>{a.id}</b><small>{a.driver_name}, {TYPE[a.type].toLowerCase()}</small><small className={a.tracking?.state === 'live' ? 'okay' : 'due'}>{where(a)}</small></span><span className={`tag ${a.free ? 'good' : ''}`}>{a.free ? 'Free' : 'Busy'}</span></li>)}</ul>{fleet.data && !fleet.data.length && <><p>Register an ambulance before you assign a transfer.</p><button className="plain" onClick={() => { location.hash = '/ambulances'; }}>Register an ambulance</button></>}{fleet.error && <p className="err">{fleet.error}</p>}</Card>}
      </Column>
      <Column side="right">{current && <Panel key={current.id} c={current} role={role} onChange={replace} />}</Column>
      <Zoom />
    </Cols></>;
}

function Panel({ c, role, onChange }: { c: Case; role: string; onChange(c: Case): void }) {
  const toast = useToast(), { busy, error, run } = useRun(), r = c.referral, a = c.ambulance, answer = c.hospital_answer, [arrived, word] = [c.driver_step === 'reached_hospital', c.eta?.to === 'pickup' ? 'to the pickup' : 'to the hospital'];
  const act = (f: () => Promise<Case>, done: string) => void run(async () => { onChange(await f()); toast(done); });
  return <>
    <section className="card review" aria-label="Selected transfer" data-code={c.patient_code}>
      <div className="eta"><div><strong>{arrived ? 'Here' : c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} min` : c.patient_code}</strong><span className="soft">{c.eta && !arrived ? `${a?.id}, ${km(c.eta.distance_m)} ${word}. Between ${Math.round(c.eta.minutes_low)} and ${Math.round(c.eta.minutes_high)} min` : stage(c)[0]}</span></div><Urgent c={c} /></div>
      {(c.eta || arrived) && <div className="inrow"><h2>{c.patient_code}</h2><Status c={c} /></div>}
      {r && <p>{r.reason}</p>}
      <Facts rows={[['From', c.sending_hospital?.name], ['To', c.receiving_hospital?.name], ['Age', r && AGE[r.age_group]], ['Needs', needs(c)], ['Asked for', c.ambulance_type && TYPE[c.ambulance_type]], ['Contact', r?.contact_person], ['Note', r?.note], ['Ambulance', a && `${a.id}, ${a.driver_name}`], ['On board', a?.equipment.map(e => KIT[e]).join(', ')], ['Hospital says', { waiting: 'No answer yet', accepted: 'Accepted', accepted_with_limits: 'Accepted with limits', declined: 'Declined' }[answer.state]], ['Limits', answer.limits], ['Reason', answer.reason], ['Last position', c.position && `${c.position.stale ? 'Old, ' : ''}${c.position.age_s < 90 ? `${c.position.age_s} s ago` : minutes(c.position.age_s) + ' ago'}${c.position.simulated ? ', simulated' : ''}`]]} />
      {c.eta && <p className="soft small">Estimate, not checked for ambulances. {c.eta.how}</p>}
      {c.help && !c.help.seen_at && <p className="note"><b>{HELP[c.help.kind]}</b><br />Asked by the driver at {time(c.help.at)}.</p>}
      {error && <p className="err" role="alert">{error}</p>}
      {role === 'receiving_hospital' && <Receive c={c} busy={busy} act={act} />}
      {role === 'sending_hospital' && <Send c={c} busy={busy} act={act} />}
      {role === 'ambulance_service' && <Dispatch c={c} busy={busy} act={act} />}
    </section>
    {!!c.checklist?.length && c.status === 'open' && answer.state !== 'waiting' && <Prepare c={c} mine={role === 'receiving_hospital'} busy={busy} act={act} />}
    <Times c={c} />
  </>;
}
type Act = (f: () => Promise<Case>, done: string) => void;
/** What is really known about where an ambulance is. */
const where = (a: Raw.FleetAmbulance) => { const t = a.tracking; return !t ? (a.lat === null ? 'Position not known' : 'Position known') : t.state === 'live' ? `GPS active${t.accuracy_m ? `, ±${Math.round(t.accuracy_m)} m` : ''}` : t.state === 'stale' ? `${t.connected ? 'GPS signal lost' : 'Disconnected'}. Last seen ${ago(t.age_s)}` : t.state === 'off' ? `GPS tracking off. Last seen ${ago(t.age_s)}` : 'No GPS data yet'; };
interface Part { c: Case; busy: boolean; act: Act }
/** A line of text that is asked for before something is done. */
function Ask({ label, go, busy, onGo, onBack, optional, start = '' }: { label: string; go: string; busy: boolean; onGo(text: string): void; onBack(): void; optional?: boolean; start?: string }) {
  const [text, setText] = useState(start);
  return <form onSubmit={e => { e.preventDefault(); if (text.trim() || optional) onGo(text.trim()); }}><label>{label}<input autoFocus maxLength={280} value={text} onChange={e => setText(e.target.value)} /></label><p className="soft small">Do not write names, phone numbers or ID numbers.</p><div className="two"><button type="button" className="plain" onClick={onBack}>Back</button><button className="main" disabled={busy || (!optional && !text.trim())}>{go}</button></div></form>;
}
function Receive({ c, busy, act }: Part) {
  const [ask, setAsk] = useState<'' | 'limits' | 'decline' | 'missing' | 'gate'>(''), answer = c.hospital_answer.state, can = c.status === 'open' && c.driver_step !== 'reached_hospital';
  const send = (a: Raw.AnswerIn, done: string) => act(() => server.answer(c.id, a), done), late = c.status === 'waiting_for_confirmation' || c.driver_step === 'reached_hospital';
  if (ask === 'limits') return <Ask label="What are the limits?" go="Accept with limits" busy={busy} onBack={() => setAsk('')} onGo={t => { setAsk(''); send({ answer: 'accepted_with_limits', limits: t }, 'Accepted with limits'); }} />;
  if (ask === 'decline') return <Ask label="Why can you not take the patient?" go="Decline" busy={busy} onBack={() => setAsk('')} onGo={t => { setAsk(''); send({ answer: 'declined', reason: t }, 'Declined. The other hospital was told.'); }} />;
  if (ask === 'missing') return <Ask label="Anything to add? Optional" optional go="Patient is not here" busy={busy} onBack={() => setAsk('')} onGo={t => { setAsk(''); act(() => server.notArrived(c.id, t || undefined), 'Reported as not here'); }} />;
  if (ask === 'gate') return <Ask label="Which gate should the ambulance use?" go="Tell the driver" busy={busy} start={c.readiness?.entry_gate ?? ''} onBack={() => setAsk('')} onGo={t => { setAsk(''); act(() => server.gate(c.id, t), 'The driver was told'); }} />;
  return <>
    {answer === 'waiting' && can && <><button className="main" disabled={busy} onClick={() => send({ answer: 'accepted' }, 'Accepted. The other hospital was told.')}>Accept the patient</button><div className="two"><button className="plain" disabled={busy} onClick={() => setAsk('limits')}>Accept with limits</button><button className="plain" disabled={busy} onClick={() => setAsk('decline')}>Decline</button></div></>}
    {late && !c.confirmation?.hospital_at && <><button className="main" disabled={busy} onClick={() => act(() => server.received(c.id), 'Patient received')}>Patient received</button><button className="plain" disabled={busy} onClick={() => setAsk('missing')}>The patient is not here</button></>}
    {can && answer !== 'waiting' && <><p className="soft">Entrance told to the driver: <b>{c.readiness?.entry_gate}</b></p><button className="plain" disabled={busy} onClick={() => setAsk('gate')}>Change the entrance</button></>}
  </>;
}
function Send({ c, busy, act }: Part) {
  const [ask, setAsk] = useState<'' | 'hospital' | 'cancel'>(''), [found, setFound] = useState<Raw.ShortlistHospital[] | null>(null), [to, setTo] = useState(''), [why, setWhy] = useState(''), declined = c.hospital_answer.state === 'declined', { error, run } = useRun();
  useEffect(() => { if (ask === 'hospital') void run(async () => setFound((await server.shortlist(c.needs ?? [], c.id)).hospitals.filter(h => h.id !== c.receiving_hospital?.id && h.id !== c.sending_hospital?.id))); }, [ask]);
  if (c.status !== 'open' || c.driver_step === 'reached_hospital') return c.next_action === 'check_not_arrived' ? <p className="note">The hospital says that the patient has not come. Call them and the ambulance service.</p> : null;
  if (ask === 'cancel') return <Ask label="Why is the transfer cancelled?" go="Cancel the transfer" busy={busy} onBack={() => setAsk('')} onGo={t => { setAsk(''); act(() => server.cancelCase(c.id, t), 'Transfer cancelled'); }} />;
  if (ask === 'hospital') return <fieldset><legend>Choose another hospital</legend>{error && <p className="err">{error}</p>}{!found && !error && <p role="status">Looking</p>}<Hospitals list={found ?? []} to={to} onPick={setTo} />{!declined && <label>Why change?<input maxLength={280} value={why} onChange={e => setWhy(e.target.value)} /></label>}<div className="two"><button className="plain" onClick={() => setAsk('')}>Back</button><button className="main" disabled={busy || !to || (!declined && !why.trim())} onClick={() => act(() => server.changeHospital(c.id, to, why.trim() || undefined), 'The new hospital was asked')}>Ask this hospital</button></div></fieldset>;
  return <>{declined && <p className="note">This hospital declined. Choose another one now.</p>}<button className={declined ? 'main' : 'plain'} disabled={busy} onClick={() => setAsk('hospital')}>Choose another hospital</button><button className="link" disabled={busy} onClick={() => setAsk('cancel')}>Cancel the transfer</button></>;
}
export function Hospitals({ list, to, onPick }: { list: Raw.ShortlistHospital[]; to: string; onPick(id: string): void }) {
  return <div className="opts">{list.map(h => <label key={h.id}><input type="radio" name="to" checked={to === h.id} onChange={() => onPick(h.id)} /><span><b>{h.name}</b><small className={h.matches ? 'okay' : 'due'}>{h.matches ? 'Has what you asked for' : h.missing.length ? `Missing: ${h.missing.map(n => NEED[n]).join(', ')}` : 'Not known if it has what you need'}</small>{!!h.unknown?.length && <small className="due">Nobody told: {h.unknown.map(n => NEED[n]).join(', ')}. Call them</small>}<small>{h.status_note}</small></span><strong>{h.estimate ? `${Math.round(h.estimate.minutes)} min` : 'Not known'}</strong></label>)}</div>;
}
function Dispatch({ c, busy, act }: Part) {
  const [open, setOpen] = useState(!c.ambulance), [free, setFree] = useState<Raw.FreeAmbulance[] | null>(null), [car, setCar] = useState(''), [why, setWhy] = useState(''), [ask, setAsk] = useState(false), { error, run } = useRun(), can = c.status === 'open';
  useEffect(() => { if (!open || !can) return; const go = () => void run(async () => { const l = await server.freeAmbulances(c.id); setFree(l); setCar(id => (l.some(x => x.id === id) ? id : '')); }); go(); const t = setInterval(go, 10000); return () => clearInterval(t); }, [open, can, c.id]);
  const picked = free?.find(x => x.id === car), basic = picked?.type === 'basic' && c.ambulance_type === 'advanced', reason = !!c.ambulance || basic;
  if (ask) return <Ask label="How do you know that the crew has finished?" go="Free the ambulance" busy={busy} onBack={() => setAsk(false)} onGo={t => { setAsk(false); act(() => server.freeAmbulance(c.id, t), 'The ambulance is free'); }} />;
  return <>
    {c.help && !c.help.seen_at && <button className="main" disabled={busy} onClick={() => act(() => server.helpSeen(c.id), 'The driver knows that you saw it')}>I am helping the driver</button>}
    {c.next_action === 'free_ambulance' && <button className="main" onClick={() => setAsk(true)}>Free the ambulance</button>}
    {can && open && <fieldset><legend>{c.ambulance ? 'Send another ambulance' : 'Choose an ambulance'}</legend>{error && <p className="err" role="alert">{error}</p>}<div className="opts">{(free ?? []).map(x => <label key={x.id}><input type="radio" name="car" checked={car === x.id} onChange={() => setCar(x.id)} /><span><b>{x.id}</b><small>{x.driver_name}, {TYPE[x.type].toLowerCase()}</small>{x.warnings.map(w => <small key={w} className="due">{w}</small>)}</span><strong>{x.estimate ? `${Math.round(x.estimate.minutes)} min` : 'Position not known'}</strong></label>)}</div>{free && !free.length && <p>No ambulance is free right now. This list updates by itself.</p>}{!free && !error && <p role="status">Looking for free ambulances</p>}
      {picked && reason && <label>{basic ? 'Why is a basic ambulance safe for this patient?' : 'Why change the ambulance?'}<input maxLength={280} value={why} onChange={e => setWhy(e.target.value)} /></label>}
      <button className="main" disabled={busy || !car || (reason && !why.trim())} onClick={() => act(() => server.assign(c.id, { ambulance_id: car, ...(c.ambulance ? { reason: why.trim() } : {}), ...(basic ? { basic_reason: why.trim() } : {}) }).then(x => { setOpen(false); return x; }), `${car} was sent`)}>{c.ambulance ? 'Change the ambulance' : 'Send this ambulance'}</button></fieldset>}
    {can && c.ambulance && c.driver_step !== 'reached_hospital' && <button className="link" onClick={() => setOpen(!open)}>{open ? 'Keep this ambulance' : 'Change the ambulance'}</button>}
  </>;
}
function Prepare({ c, mine, busy, act }: Part & { mine: boolean }) {
  const list = c.checklist ?? [], n = list.filter(x => x.status === 'ready').length;
  return <Card name={mine ? 'Prepare' : `${c.receiving_hospital?.name} is preparing`} sub={`${n} of ${list.length} ready`} icon="list"><div className="track big"><i style={{ width: `${(n / list.length) * 100}%` }} /></div><fieldset className="needs"><legend>{mine ? 'Tick what is ready' : 'Marked by the hospital'}</legend>{list.map(x => <label key={x.id}><input type="checkbox" checked={x.status === 'ready'} disabled={!mine || busy} onChange={() => act(() => server.checklist(c.id, x.id, x.status === 'ready' ? 'not_started' : 'ready'), 'Saved')} /><span><b>{x.label.en}</b>{x.status === 'arranging' && <small className="due">Being arranged</small>}</span></label>)}</fieldset></Card>;
}
function Times({ c }: { c: Case }) {
  const t = usePoll(() => server.timeline(c.id), 20000, [c.id, c.updated_at]);
  return <Card name="Times" sub="What happened when" icon="log"><ul className="line">{(t.data?.steps ?? []).map((s, n) => <li key={n}><time dateTime={s.at}>{time(s.at)}</time><span>{s.step in STEP ? STEP[s.step as keyof typeof STEP].done : s.step.replaceAll('_', ' ').replace(/^./, x => x.toUpperCase())}</span></li>)}</ul>{t.error && <p className="err">{t.error}</p>}</Card>;
}

/** Every transfer of this person, also the finished ones. */
export function TransferList({ role }: { role: string }) {
  const { cases, error } = useCases(), [q, setQ] = useState(''), [only, setOnly] = useState<'all' | 'running' | 'over'>('all');
  const rows = (cases ?? []).filter(c => (only === 'all' || running(c) === (only === 'running')) && `${c.patient_code} ${c.sending_hospital?.name} ${c.receiving_hospital?.name} ${c.ambulance?.id ?? ''}`.toLowerCase().includes(q.trim().toLowerCase()));
  const open = (c: Case) => { try { sessionStorage.setItem(chosenKey, c.id); } catch { /* private window */ } location.hash = '/transfers'; };
  const cell = (label: string, v: ReactNode) => <td data-label={label}>{v}</td>;
  return <div className="page card"><div className="inner"><div className="inrow"><h2>Transfers</h2>{role === 'sending_hospital' && <button className="main" onClick={() => { location.hash = '/send'; }}>Send a patient</button>}</div><p className="soft">Patients are shown by code, never by name.</p>
    <div className="find"><label>Find a transfer<input type="search" placeholder="Code, hospital or ambulance" value={q} onChange={e => setQ(e.target.value)} /></label><div className="pick">{([['all', 'All'], ['running', 'Running'], ['over', 'Finished']] as const).map(([v, t]) => <button key={v} aria-pressed={only === v} onClick={() => setOnly(v)}>{t}</button>)}</div></div>
    {error && <p className="err" role="alert">{error}</p>}
    {rows.length > 0 && <div className="tablebox"><table><thead><tr><th>Patient code</th><th>Urgency</th><th>From</th><th>To</th><th>Status</th><th>Started</th><th><span className="vh">Open</span></th></tr></thead><tbody>{rows.map(c => <tr key={c.id}>{cell('Code', <b>{c.patient_code}</b>)}{cell('Urgency', <Urgent c={c} />)}{cell('From', c.sending_hospital?.name)}{cell('To', c.receiving_hospital?.name)}{cell('Status', <Status c={c} />)}{cell('Started', time(c.created_at))}{cell('', running(c) && <button className="plain" aria-label={`Open ${c.patient_code}`} onClick={() => open(c)}>Open</button>)}</tr>)}</tbody></table></div>}
    {cases && !rows.length && <p className="empty">{cases.length ? 'No transfer matches.' : role === 'sending_hospital' ? 'No transfers yet. Choose “Send a patient” to start one.' : role === 'receiving_hospital' ? 'No transfers yet. Requests from other hospitals appear here.' : 'No transfers yet. They appear when a hospital sends a patient.'}</p>}{!cases && !error && <p role="status">Loading</p>}</div></div>;
}
