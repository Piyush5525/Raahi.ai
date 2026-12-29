import { useState, type ReactNode } from 'react';
import { AmbulancePicture } from '../../components/shell';
import { Icon } from '../../components/icons';
import { ago, Facts, km, time, usePoll, useRun, useToast } from '../../components/ui';
import { server } from '../../config';
import { AGE, HELP, KIT, stage, STEP, TYPE, type Case } from '../care';
import { Dispatch, Receive, Send, type Act } from '../CaseForms';
import { needs, Status, Urgent } from '../parts';
import { arrived, arrivesAt, minutesOf } from './facts';
import { AuditLog } from '../CaseRecord';
import { Readiness } from './Readiness';

interface Props { c: Case; role: string; follow: boolean; onBack(): void; onFollow?: () => void; onChange(c: Case): void }
type Steps = { step: string; at: string }[];
const wordsOf = (step: string) => (step in STEP ? STEP[step as keyof typeof STEP].done : step.replaceAll('_', ' ').replace(/^./, x => x.toUpperCase()));

/** Everything about the chosen transfer. When the map rides behind the ambulance, its trip stands on the left and the patient on the right. */
export function CasePanel({ c, role, follow, onBack, onFollow, onChange }: Props) {
  const toast = useToast(), { busy, error, run } = useRun();
  const act: Act = (f, done) => void run(async () => { onChange(await f()); toast(done); });
  const line = usePoll(() => server.timeline(c.id), 20000, [c.id, c.updated_at]), steps: Steps = line.data?.steps ?? [];
  const shown = c.checklist?.length && c.status === 'open' && c.hospital_answer.state !== 'waiting';
  const ready = shown ? <Readiness c={c} mine={role === 'receiving_hospital'} busy={busy} act={act} bar={follow} /> : null;
  const forms = (
    <>
      {c.help && !c.help.seen_at && <p className="note"><b>{HELP[c.help.kind]}</b><br />Asked by the driver at {time(c.help.at)}.</p>}
      {error && <p className="err" role="alert">{error}</p>}
      {role === 'receiving_hospital' && <Receive c={c} busy={busy} act={act} />}
      {role === 'sending_hospital' && <Send c={c} busy={busy} act={act} />}
      {role === 'ambulance_service' && <Dispatch c={c} busy={busy} act={act} />}
    </>
  );
  const back = <button className="backrow" onClick={onBack}><Icon name="back" />All transfers</button>;
  if (follow) {
    return (
      <>
        <aside className="side left wide glass-panel in-l" aria-label="The trip">{back}<Arrival c={c} plain /><Trip c={c} steps={steps} /><Crew c={c} /></aside>
        <aside className="side right short glass-panel in-r" aria-label="Selected transfer" data-code={c.patient_code}><Patient c={c} /><PatientFacts c={c} />{forms}{ready}</aside>
      </>
    );
  }
  return (
    <aside className="side right glass-panel in-r" aria-label="Selected transfer" data-code={c.patient_code}>
      {back}
      <Arrival c={c} />
      <Times c={c} steps={steps} />
      {onFollow && <button className="link followlink" onClick={onFollow}>Follow {c.ambulance?.id}</button>}
      <Patient c={c} />
      {forms}
      <Tabs tabs={[['Patient', <PatientFacts c={c} />], ['Ambulance', <Crew c={c} />], ['History', <><History steps={steps} error={line.error} /><h3>Who did what</h3><AuditLog id={c.id} mark={c.updated_at} /></>]]} />
      {ready}
    </aside>
  );
}

function Arrival({ c, plain }: { c: Case; plain?: boolean }) {
  const here = arrived(c), eta = here ? null : c.eta, old = c.position?.stale || (eta && eta.live_position === false);
  return (
    <div className={`arrival${plain ? ' plainly' : ''}`}>
      <strong className={here || c.eta ? undefined : 'words'}>{here ? 'Here' : minutesOf(c) ?? (c.ambulance ? 'No time yet' : 'No ambulance')}</strong>
      {c.ambulance && <b>Ambulance {c.ambulance.id}</b>}
      {eta && arrivesAt(c) && <b className="arrives">Arrives about {time(arrivesAt(c))}</b>}
      {eta && <span className="quiet">{km(eta.distance_m)} to the {eta.to === 'pickup' ? 'pickup' : 'hospital'}</span>}
      {eta && <span className="quiet">Estimate: {Math.round(eta.minutes_low)} to {Math.round(eta.minutes_high)} min</span>}
      {old && !here && <span className="oldplace">{c.position ? `Old position, seen ${ago(c.position.age_s)}` : 'Position not known'}</span>}
      {c.position?.simulated && <span className="tag sim">SIMULATED</span>}
      {!plain && c.ambulance && <AmbulancePicture className="van drive" />}
    </div>
  );
}

/** Four times: three that have happened, and the arrival, which is an estimate until then. */
function Times({ c, steps }: { c: Case; steps: Steps }) {
  if (!c.ambulance) return null;
  const seen = (step: string) => steps.findLast(s => s.step === step)?.at, there = seen('reached_hospital'), due = arrivesAt(c);
  const list: [string, string | null | undefined, string][] = [['Sent', c.ambulance.assigned_at, 'past'], ['At pickup', seen('reached_patient'), 'past'], ['Left pickup', seen('on_the_way'), 'past'], there ? ['Arrived', there, 'past'] : ['Arrives, about', due, 'due']];
  return <ol className="times">{list.map(([name, at, look]) => <li key={name} className={at ? look : ''}><b>{time(at)}</b>{name}</li>)}</ol>;
}

function Patient({ c }: { c: Case }) {
  return (
    <div className="who2">
      <div className="inrow"><h2>{c.patient_code}</h2><Urgent c={c} /></div>
      {c.referral && <p>{c.referral.reason}</p>}
      <Status c={c} />
    </div>
  );
}

function PatientFacts({ c }: { c: Case }) {
  const r = c.referral, answer = c.hospital_answer;
  return <Facts rows={[
    ['Age', r && AGE[r.age_group]], ['Needs', needs(c)], ['From', c.sending_hospital?.name], ['To', c.receiving_hospital?.name],
    ['Hospital', { waiting: 'No answer yet', accepted: 'Accepted', accepted_with_limits: 'Accepted with limits', declined: 'Declined' }[answer.state]],
    ['Limits', answer.limits], ['Reason', answer.reason], ['Contact', r?.contact_person], ['Note', r?.note],
  ]} />;
}

function Crew({ c }: { c: Case }) {
  const a = c.ambulance, p = c.position;
  if (!a) return <p>No ambulance is chosen yet{c.ambulance_type ? `. Asked for: ${TYPE[c.ambulance_type].toLowerCase()}` : ''}.</p>;
  return (
    <>
      <Facts rows={[
        ['Driver', a.driver_name], ['Type', TYPE[a.type]], ['Asked for', c.ambulance_type && TYPE[c.ambulance_type]], ['On board', a.equipment.map(e => KIT[e]).join(', ')],
        ['Position', p ? `${p.stale ? 'Old, ' : ''}${ago(p.age_s)}${p.simulated ? ', simulated' : ''}` : 'Not known'],
      ]} />
      {c.eta && !arrived(c) && <p className="quiet small">Not checked for ambulances. {c.eta.how}</p>}
    </>
  );
}

function History({ steps, error }: { steps: Steps; error: string }) {
  return <>{steps.length > 0 && <ul className="line">{steps.map((s, n) => <li key={n}><time dateTime={s.at}>{time(s.at)}</time><span>{wordsOf(s.step)}</span></li>)}</ul>}{error && <p className="err">{error}</p>}</>;
}

/** The trip as a line of dots, for the view that follows the ambulance. */
function Trip({ c, steps }: { c: Case; steps: Steps }) {
  const at = (s: string) => steps.findLast(x => x.step === s)?.at, due = arrivesAt(c), now = !arrived(c) && c.position;
  const rows: [string, string | null | undefined, string, string][] = [
    ['done', c.ambulance?.assigned_at, 'Ambulance sent', c.ambulance?.id ?? ''], ['done', at('reached_patient'), 'At the pickup', c.sending_hospital?.name ?? ''], ['done', at('on_the_way'), 'Left the pickup', 'Patient on board'],
    ['now', now ? now.at : null, stage(c)[0], c.eta ? `${km(c.eta.distance_m)} to go` : ''], ['next', due, 'Arrives, about', c.receiving_hospital?.name ?? ''], ['done', at('reached_hospital'), 'Arrived', c.receiving_hospital?.name ?? ''],
  ];
  return <ol className="tripline">{rows.filter(r => r[1]).map(([look, t, name, more]) => <li key={name + look} className={look}><time dateTime={t!}>{time(t)}</time><span><b>{name}</b><small>{more}</small></span></li>)}</ol>;
}

function Tabs({ tabs }: { tabs: [string, ReactNode][] }) {
  const [at, setAt] = useState(0);
  const keys = (e: React.KeyboardEvent) => { const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!by) return; const n = (at + by + tabs.length) % tabs.length; setAt(n); (e.currentTarget.children[n] as HTMLElement).focus(); };
  return (
    <div className="tabbed">
      <div className="tabs" role="tablist" aria-label="About this transfer" style={{ '--n': tabs.length, '--i': at } as React.CSSProperties} onKeyDown={keys}>
        {tabs.map(([name], n) => <button key={name} role="tab" id={`tab${n}`} aria-controls="tabpanel" aria-selected={n === at} tabIndex={n === at ? 0 : -1} onClick={() => setAt(n)}>{name}</button>)}
      </div>
      <div className="swap" key={at} role="tabpanel" id="tabpanel" aria-labelledby={`tab${at}`}>{tabs[at][1]}</div>
    </div>
  );
}
