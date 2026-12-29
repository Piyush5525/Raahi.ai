import type { CareNeed, Raw } from '@raahi/shared';
import { useMemo, useState } from 'react';
import { useShell } from '../components/shell';
import { useRun, useToast } from '../components/ui';
import { server } from '../config';
import { Hospitals } from './CaseForms';
import { SendCheck } from './SendCheck';
import { EMPTY, PatientForm, problem, type Form } from './SendForm';
import { SendSide } from './SendSide';
import { useNoteReader } from './useNoteReader';

const STEPS = [
  { name: 'Patient', title: 'Send a patient', lead: 'No names, phone numbers, addresses or ID numbers. The patient gets a code.', go: 'Next: hospital' },
  { name: 'Hospital', title: 'Where to?', lead: 'Nearest first among those that have what you asked for. You choose.', go: 'Next: check' },
  { name: 'Check', title: 'Check and send', lead: 'The hospital must accept, and the ambulance service sends an ambulance.', go: 'Send the request' },
];

/** The patient, then the hospital, then a last look. The ambulance service chooses the ambulance. */
export function SendPatient() {
  const [step, setStep] = useState(0), [form, setForm] = useState<Form>(EMPTY), [to, setTo] = useState('');
  const [list, setList] = useState<Raw.ShortlistHospital[] | null>(null), [checked, setChecked] = useState(false);
  const { busy, error, setError, run } = useRun(), toast = useToast(), { hospital: here } = useShell();
  // the same number for every try, so that a second tap or a retry can never make a second transfer
  const request = useMemo(() => crypto.randomUUID(), []);
  const hospital = list?.find(h => h.id === to), now = STEPS[step];

  const fill = (more: Partial<Form>) => { setForm(f => ({ ...f, ...more })); setChecked(false); setError(''); };
  const reader = useNoteReader(fill), change = (more: Partial<Form>) => { reader.touch(more); fill(more); };
  const go = (n: number) => { setStep(n); setError(''); document.querySelector('.sendbody')?.scrollTo(0, 0); };
  const find = () => {
    const bad = problem(form);
    if (bad) return setError(bad);
    void run(async () => { setList((await server.shortlist(form.needs as CareNeed[])).hospitals); go(1); });
  };
  const send = () => void run(async () => {
    const c = await server.createCase({
      priority: form.priority as never, reason: form.reason.trim(), needs: form.needs, other_need: form.needs.includes('other') ? form.other_need.trim() : null,
      age_group: form.age_group as never, ambulance_type: form.ambulance_type as never, receiving_hospital: to, contact_person: form.contact_person.trim(),
      note: form.note.trim() || null, ai_filled: reader.filled, staff_confirmed: checked, request_id: request,
    });
    toast(`${c.receiving_hospital?.name} was asked. Patient code ${c.patient_code}.`);
    try { sessionStorage.setItem('raahi.chosen', c.id); } catch { /* private window */ }
    location.hash = '/transfers';
  });

  return (
    <div className="page glass-panel split in-b">
      <div className="sendmain">
        <header className="sendhead">
          <div><h2>{now.title}</h2><p className="lead">{now.lead}</p></div>
          <ol className="bar3" aria-label="Steps">{STEPS.map((s, i) => <li key={s.name} className={i <= step ? 'on' : undefined} aria-current={i === step ? 'step' : undefined}>{s.name}</li>)}</ol>
        </header>
        <div className="sendbody" key={step}>
          {step === 0 && <PatientForm form={form} onChange={change} reader={reader} />}
          {step === 1 && (
            <>
              <Hospitals list={list ?? []} to={to} onPick={id => { setTo(id); setError(''); }} />
              <p className="lead">Beds and equipment are what each hospital told RAAHI. “Not known” means that nobody told it: call the hospital. The minutes are assumed for ordinary cars, without live traffic.</p>
            </>
          )}
          {step === 2 && <SendCheck form={form} hospital={hospital} filled={reader.filled} checked={checked} onCheck={setChecked} />}
        </div>
        <footer className="sendfoot">
          {error && <p className="err" role="alert">{error}</p>}
          {step > 0 && <button className="plain" onClick={() => go(step - 1)}>Back</button>}
          <button className="main" disabled={busy || (step === 1 && !to) || (step === 2 && !checked)} onClick={step === 0 ? find : step === 1 ? () => go(2) : send}>{busy ? 'Please wait' : now.go}</button>
        </footer>
      </div>
      <SendSide step={step} form={form} from={here} hospital={hospital} />
    </div>
  );
}
