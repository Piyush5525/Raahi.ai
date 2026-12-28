import type { CareNeed, Raw } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { useRun, useToast } from '../components/ui';
import { server } from '../config';
import { AGE, NEED, PRIORITY, TYPE } from './care';
import { Hospitals } from './HospitalApp';

type Form = Pick<Raw.ReferralIn, 'reason' | 'needs' | 'contact_person'> & { priority: Raw.ReferralIn['priority'] | ''; age_group: Raw.ReferralIn['age_group'] | ''; ambulance_type: Raw.ReferralIn['ambulance_type'] | ''; other_need: string; note: string };
type Sample = Pick<Raw.ReferralIn, 'priority' | 'reason' | 'needs' | 'age_group' | 'ambulance_type'> & { other_need?: string };
const EMPTY: Form = { priority: '', reason: '', needs: [], other_need: '', age_group: '', ambulance_type: '', contact_person: '', note: '' };
const STEPS = ['Patient', 'Hospital', 'Check and send'];
/** The patient, then the hospital, then a last look. The ambulance service chooses the ambulance. */
export function SendPatient() {
  const [step, setStep] = useState(0), [f, setF] = useState<Form>(EMPTY), [to, setTo] = useState(''), [list, setList] = useState<Raw.ShortlistHospital[] | null>(null), [checked, setChecked] = useState(false), [demo, setDemo] = useState<Sample[]>([]), { busy, error, setError, run } = useRun(), toast = useToast();
  // the same number for every try, so that a second tap or a retry can never make a second transfer
  const request = useMemo(() => crypto.randomUUID(), []);
  useEffect(() => { void server.options().then(o => setDemo(o.sample_referrals as unknown as Sample[])).catch(() => {}); }, []);
  const set = (more: Partial<Form>) => { setF(o => ({ ...o, ...more })); setChecked(false); setError(''); }, go = (n: number) => { setStep(n); setError(''); };
  const next = () => {
    const bad = !f.priority ? 'Choose how urgent it is.' : !f.reason.trim() ? 'Write the main problem.' : !f.age_group ? 'Choose the age group.' : f.needs.includes('other') && !f.other_need.trim() ? 'Write what else is needed.' : !f.ambulance_type ? 'Choose the kind of ambulance.' : !f.contact_person.trim() ? 'Write who to call at your hospital, for example “Emergency desk”.' : '';
    if (bad) return setError(bad);
    void run(async () => { setList((await server.shortlist(f.needs)).hospitals); go(1); });
  };
  const send = () => void run(async () => {
    const c = await server.createCase({ priority: f.priority as never, reason: f.reason.trim(), needs: f.needs, other_need: f.needs.includes('other') ? f.other_need.trim() : null, age_group: f.age_group as never, ambulance_type: f.ambulance_type as never, receiving_hospital: to, contact_person: f.contact_person.trim(), note: f.note.trim() || null, staff_confirmed: checked, request_id: request });
    toast(`${c.receiving_hospital?.name} was asked. Patient code ${c.patient_code}.`); try { sessionStorage.setItem('raahi.chosen', c.id); } catch { /* private window */ } location.hash = '/transfers';
  });
  const pick = <T extends string>(legend: string, all: Record<T, string>, on: (k: T) => boolean, tap: (k: T) => void) => <fieldset className="wide2"><legend>{legend}</legend><div className="pick">{(Object.keys(all) as T[]).map(k => <button key={k} type="button" className={k} aria-pressed={on(k)} onClick={() => tap(k)}>{all[k]}</button>)}</div></fieldset>;
  const hospital = list?.find(h => h.id === to);
  return <div className="page card"><div className="inner send"><div><h2>{['Send a patient', 'Where to?', 'Check and send'][step]}</h2><p className="soft">{['No names, phone numbers, addresses or ID numbers. The patient gets a code.', 'Nearest first among those that have what you asked for. You choose.', 'The hospital must accept, and the ambulance service sends an ambulance.'][step]}</p></div>
    <ol className="steps">{STEPS.map((s, i) => <li key={s} className={i <= step ? 'on' : ''} aria-current={i === step ? 'step' : undefined}>{s}</li>)}</ol>
    {step === 0 && <div className="grid">
      {demo.length > 0 && <fieldset className="wide2"><legend>Demo: fill in a made-up patient</legend><div className="pick">{demo.map(d => <button key={d.reason} type="button" onClick={() => set({ priority: d.priority, reason: d.reason, needs: d.needs, other_need: d.other_need ?? '', age_group: d.age_group, ambulance_type: d.ambulance_type, contact_person: 'Emergency desk', note: '' })}>{d.reason}</button>)}</div></fieldset>}
      {pick('How urgent?', PRIORITY, k => f.priority === k, k => set({ priority: k }))}
      <label className="wide2">Main problem<input maxLength={200} value={f.reason} onChange={e => set({ reason: e.target.value })} /></label>
      {pick('Age group', AGE, k => f.age_group === k, k => set({ age_group: k as never }))}
      {pick('What must the hospital have?', NEED, k => f.needs.includes(k as CareNeed), k => set({ needs: f.needs.includes(k as CareNeed) ? f.needs.filter(n => n !== k) : [...f.needs, k as CareNeed] }))}
      {f.needs.includes('other') && <label className="wide2">What else is needed?<input maxLength={80} value={f.other_need} onChange={e => set({ other_need: e.target.value })} /></label>}
      {pick('Which ambulance?', TYPE, k => f.ambulance_type === k, k => set({ ambulance_type: k }))}
      <label>Who can they call at your hospital?<input maxLength={80} placeholder="Emergency desk" value={f.contact_person} onChange={e => set({ contact_person: e.target.value })} /></label><label>Note for the hospital. Optional<input maxLength={500} value={f.note} onChange={e => set({ note: e.target.value })} /></label></div>}
    {step === 1 && <><Hospitals list={list ?? []} to={to} onPick={id => { setTo(id); setError(''); }} /><p className="note">Beds and equipment are SIMULATED demo numbers. In real use, call the hospital.</p></>}
    {step === 2 && <><dl className="facts"><dt>Urgency</dt><dd>{f.priority && PRIORITY[f.priority]}</dd><dt>Problem</dt><dd>{f.reason}</dd><dt>Age</dt><dd>{AGE[f.age_group]}</dd><dt>Needs</dt><dd>{f.needs.map(n => (n === 'other' ? f.other_need : NEED[n])).join(', ') || 'Nothing special'}</dd><dt>Ambulance</dt><dd>{f.ambulance_type && TYPE[f.ambulance_type]}</dd><dt>To</dt><dd>{hospital?.name}, about {Math.round(hospital?.estimate.minutes ?? 0)} min</dd><dt>Contact</dt><dd>{f.contact_person}</dd>{f.note && <><dt>Note</dt><dd>{f.note}</dd></>}</dl><label className="tick"><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)} />I checked this. It has no name, phone number or ID number.</label></>}
    <div className="foot">{error && <p className="err" role="alert">{error}</p>}{step > 0 && <button className="plain" onClick={() => go(step - 1)}>Back</button>}<button className="main" disabled={busy || (step === 1 && !to) || (step === 2 && !checked)} onClick={step === 0 ? next : step === 1 ? () => go(2) : send}>{busy ? 'Please wait' : ['Next: hospital', 'Next: check', 'Send the request'][step]}</button></div>
  </div></div>;
}
