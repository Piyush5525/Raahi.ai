import { CATEGORY_LABEL, clock, errorText, STAGE_LABEL, STATUS_LABEL, timeAgo, type Incident } from '@raahi/shared';
import { useState } from 'react';
import { Icon } from '../components/icons';
import { api } from '../config';
import { groupOf, heard, MEANS, placeOf } from './facts';
import '../driver/driver.css';
import { StatusMark } from './StatusMark';

const HOUR = 3600000;
interface Props { incident: Incident; /** Ambulances whose way passes here. Null when it is not known. */ onWay: string[] | null; onBack(): void; onDecide(): void; onSaved(i: Incident, message: string): void }

/** Right panel: what was seen, what was decided, and what the drivers hear because of it. */
export function EvidencePanel({ incident: i, onWay, onBack, onDecide, onSaved }: Props) {
  const [error, setError] = useState('');
  const ask = async () => { try { onSaved(await api.requestEvidence(i.id), 'Evidence requested'); } catch (e) { setError(errorText(e)); } };
  const overdue = i.status === 'closed' && i.decisions[0] && Date.now() - Date.parse(i.decisions[0].at) > HOUR;
  const fresh = i.stage === 'unverified' || i.stage === 'disagree';
  return (
    <>
      <button className="backrow" onClick={onBack}><Icon name="back" />All reports</button>
      <header className="spot">
        <StatusMark i={i} large />
        <div><h2>{i.road}</h2><b className={`word ${groupOf(i) ?? ''}`}>{i.stage ? STAGE_LABEL[i.stage] : STATUS_LABEL[i.status]}</b></div>
      </header>
      <p>{placeOf(i)}.{i.stage && ` ${MEANS[i.stage]}`}</p>
      {overdue && <p className="note"><b>Closed for over an hour. Check it again.</b></p>}
      {i.conflict && <p className="note">New reports do not agree with the decision.</p>}
      <dl className="facts"><dt>Type</dt><dd>{CATEGORY_LABEL[i.category]}</dd><dt>Reports</dt><dd>{i.evidence.length}</dd></dl>
      {i.priority && i.stage !== 'over' && <Why priority={i.priority} onWay={onWay} />}
      <section className="part">
        <h2>Evidence</h2>
        <ul className="line">{[...i.evidence].sort((a, b) => b.at.localeCompare(a.at)).map((e, n) => <li key={n}><time dateTime={e.at}>{clock(e.at)}</time><span><b>{e.source}</b>, {timeAgo(e.at)}<small>{e.text}</small>{e.typed && <small>“{e.typed}” <span className="byai">Filled in by AI from these words</span></small>}</span></li>)}</ul>
      </section>
      {i.decisions.length > 0 && (
        <section className="part">
          <h2>Decisions</h2>
          <ul className="line">{i.decisions.map((d, n) => <li key={n}><time dateTime={d.at}>{clock(d.at)}</time><span><b>{d.reviewer}</b><small>{d.text}</small></span></li>)}</ul>
        </section>
      )}
      <section className="sub heard"><h3>What drivers hear now</h3><p>{heard(i)}</p></section>
      {error && <p className="err" role="alert">{error}</p>}
      <div className="acts">
        <button className="plain" onClick={() => void ask()}>Ask for more</button>
        <button className="main" onClick={onDecide}>{fresh ? 'Decide status' : 'Change status'}</button>
      </div>
    </>
  );
}

const LEVEL: Record<string, [string, string]> = { critical: ['Look at it first', 'critical'], high: ['High', 'critical'], medium: ['Medium', 'urgent'], low: ['Low', 'stable'] };
/** Why this report stands where it stands. The reasons come from fixed rules on the server, not from an AI. */
function Why({ priority, onWay }: { priority: NonNullable<Incident['priority']>; onWay: string[] | null }) {
  const [word, look] = LEVEL[priority.level] ?? [priority.level.replaceAll('_', ' '), 'urgent'];
  return (
    <section className="part why2" aria-label="Priority">
      <h2>Priority <span className={`tag ${look}`}>{word}</span></h2>
      <ul>
        {priority.reasons.map(r => <li key={r}>{sentence(r)}</li>)}
        {onWay && <li>{onWay.length ? `On the way of ${onWay.join(', ')}` : 'On the way of no ambulance now'}</li>}
      </ul>
    </section>
  );
}
const sentence = (r: string) => r.replace(/(\d+) independent source\(s\)/, (_, n: string) => `${n} independent source${n === '1' ? '' : 's'}`).replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
