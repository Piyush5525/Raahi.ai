import type { Raw } from '@raahi/shared';
import { Dialog } from '../components/Dialog';
import { time, usePoll } from '../components/ui';
import { server } from '../config';
import { STEP, type Case } from './care';
import { Status } from './parts';

const WHO: Record<string, string> = { sending_hospital: 'Sending hospital', receiving_hospital: 'Receiving hospital', ambulance_service: 'Ambulance service', driver: 'Driver', authority: 'Traffic authority', system: 'RAAHI' };
const words = (s: string) => (s in STEP ? STEP[s as keyof typeof STEP].done : s.replaceAll('_', ' ').replace(/^./, x => x.toUpperCase()));
const stamp = (iso: string) => `${new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}, ${time(iso)}`;

/** Who did what in one transfer, and when. The sending hospital sees everything, the others what their own side did. */
export function AuditLog({ id, mark }: { id: string; mark?: string | null }) {
  const { data, error } = usePoll(() => server.audit(id), 30000, [id, mark]);
  return (
    <>
      {error && <p className="err" role="alert">{error}</p>}
      {data && !data.length && <p className="quiet">Nothing is recorded for your side yet.</p>}
      {data && data.length > 0 && <ul className="line audit">{[...data].reverse().map((a: Raw.AuditRow, n) => <li key={n}><time dateTime={a.at}>{time(a.at)}</time><span><b>{WHO[a.role] ?? a.role}</b>: {words(a.action)}<small>{a.actor}{a.reason && `. ${a.reason}`}</small></span></li>)}</ul>}
    </>
  );
}

/** The record of a transfer, also of one that has ended. */
export function CaseRecord({ c, onClose }: { c: Case; onClose(): void }) {
  const line = usePoll(() => server.timeline(c.id), 60000, [c.id]);
  return (
    <Dialog title={`Record of ${c.patient_code}`} onClose={onClose}>
      <p>{c.sending_hospital?.name} to {c.receiving_hospital?.name}{c.ambulance && `, ambulance ${c.ambulance.id}`}</p>
      <Status c={c} />
      <h3>Times</h3>
      {line.error && <p className="err" role="alert">{line.error}</p>}
      <ul className="line">{(line.data?.steps ?? []).map((s, n) => <li key={n}><time dateTime={s.at}>{time(s.at)}</time><span>{words(s.step)}</span></li>)}</ul>
      <h3>Who did what</h3>
      <AuditLog id={c.id} mark={c.updated_at} />
      <p className="quiet">{c.created_at && `Begun ${stamp(c.created_at)}`}{c.closed_at && `. Ended ${stamp(c.closed_at)}`}.</p>
      <button className="main" onClick={onClose}>Close</button>
    </Dialog>
  );
}
