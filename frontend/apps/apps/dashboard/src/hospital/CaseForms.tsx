import type { Raw } from '@raahi/shared';
import { useEffect, useState } from 'react';
import { useRun } from '../components/ui';
import { server } from '../config';
import { NEED, TYPE, type Case } from './care';

export type Act = (f: () => Promise<Case>, done: string) => void;
/** What each side can do now with a transfer. */
export interface Part { c: Case; busy: boolean; act: Act }
/** A line of text that is asked for before something is done. */
export function Ask({ label, go, busy, onGo, onBack, optional, start = '' }: { label: string; go: string; busy: boolean; onGo(text: string): void; onBack(): void; optional?: boolean; start?: string }) {
  const [text, setText] = useState(start);
  return <form onSubmit={e => { e.preventDefault(); if (text.trim() || optional) onGo(text.trim()); }}><label>{label}<input autoFocus maxLength={280} value={text} onChange={e => setText(e.target.value)} /></label><p className="soft small">Do not write names, phone numbers or ID numbers.</p><div className="two"><button type="button" className="plain" onClick={onBack}>Back</button><button className="main" disabled={busy || (!optional && !text.trim())}>{go}</button></div></form>;
}
export function Receive({ c, busy, act }: Part) {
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
export function Send({ c, busy, act }: Part) {
  const [ask, setAsk] = useState<'' | 'hospital' | 'cancel'>(''), [found, setFound] = useState<Raw.ShortlistHospital[] | null>(null), [to, setTo] = useState(''), [why, setWhy] = useState(''), declined = c.hospital_answer.state === 'declined', { error, run } = useRun();
  useEffect(() => { if (ask === 'hospital') void run(async () => setFound((await server.shortlist(c.needs ?? [], c.id)).hospitals.filter(h => h.id !== c.receiving_hospital?.id && h.id !== c.sending_hospital?.id))); }, [ask]);
  if (c.status !== 'open' || c.driver_step === 'reached_hospital') return c.next_action === 'check_not_arrived' ? <p className="note">The hospital says that the patient has not come. Call them and the ambulance service.</p> : null;
  if (ask === 'cancel') return <Ask label="Why is the transfer cancelled?" go="Cancel the transfer" busy={busy} onBack={() => setAsk('')} onGo={t => { setAsk(''); act(() => server.cancelCase(c.id, t), 'Transfer cancelled'); }} />;
  if (ask === 'hospital') return <fieldset><legend>Choose another hospital</legend>{error && <p className="err">{error}</p>}{!found && !error && <p role="status">Looking</p>}<Hospitals list={found ?? []} to={to} onPick={setTo} />{!declined && <label>Why change?<input maxLength={280} value={why} onChange={e => setWhy(e.target.value)} /></label>}<div className="two"><button className="plain" onClick={() => setAsk('')}>Back</button><button className="main" disabled={busy || !to || (!declined && !why.trim())} onClick={() => { setAsk(''); act(() => server.changeHospital(c.id, to, why.trim() || undefined), 'The new hospital was asked'); }}>Ask this hospital</button></div></fieldset>;
  return <>{declined && <p className="note">This hospital declined. Choose another one now.</p>}<button className={declined ? 'main' : 'plain'} disabled={busy} onClick={() => setAsk('hospital')}>Choose another hospital</button><button className="link" disabled={busy} onClick={() => setAsk('cancel')}>Cancel the transfer</button></>;
}
export function Hospitals({ list, to, onPick }: { list: Raw.ShortlistHospital[]; to: string; onPick(id: string): void }) {
  return <div className="opts">{list.map(h => <label key={h.id}><input type="radio" name="to" checked={to === h.id} onChange={() => onPick(h.id)} /><span><b>{h.name}</b><small className={h.matches ? 'okay' : 'due'}>{h.matches ? 'Has what you asked for' : h.missing.length ? `Missing: ${h.missing.map(n => NEED[n]).join(', ')}` : 'Not known if it has what you need'}</small>{!!h.unknown?.length && <small className="due">Nobody told: {h.unknown.map(n => NEED[n]).join(', ')}. Call them</small>}<small>{h.status_note}</small></span><strong>{h.estimate ? `${Math.round(h.estimate.minutes)} min` : 'Not known'}</strong></label>)}</div>;
}
export function Dispatch({ c, busy, act }: Part) {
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
