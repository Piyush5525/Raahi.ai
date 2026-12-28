import { running, type Case } from './care';
import { arrivesAt, DUE, minutesOf } from './live/facts';

interface Props { cases: Case[]; onOpen(c: Case): void }

/** The first transfer that waits for this person. */
export function NeedsYou({ cases, onOpen }: Props) {
  const due = cases.filter(c => running(c) && c.next_action), c = due[0];
  if (!c) return null;
  return (
    <section className="glass-panel notice in-b">
      <div>
        <h3>{DUE[c.next_action!] ?? 'This transfer needs you'}</h3>
        <p>{c.patient_code}, {c.sending_hospital?.name} to {c.receiving_hospital?.name}{due.length > 1 && `. ${due.length - 1} more ${due.length > 2 ? 'wait' : 'waits'} for you`}</p>
      </div>
      <button className="main" onClick={() => onOpen(c)}>Open</button>
    </section>
  );
}

/** The next ambulance to reach its hospital, when that time is known. */
export function ArrivesNext({ cases, onOpen }: Props) {
  const c = cases.filter(x => running(x) && arrivesAt(x)).sort((a, b) => arrivesAt(a)!.localeCompare(arrivesAt(b)!))[0];
  if (!c) return null;
  const list = c.checklist ?? [], ready = list.filter(x => x.status === 'ready').length;
  return (
    <section className="glass-panel notice in-b">
      <strong className="mins">{minutesOf(c)}</strong>
      <div>
        <h3>{c.patient_code} arrives next</h3>
        <p>Estimate.{list.length > 0 && ` ${ready} of ${list.length} things are ready.`}</p>
      </div>
      <button className="plain" onClick={() => onOpen(c)}>Show on the map</button>
    </section>
  );
}
