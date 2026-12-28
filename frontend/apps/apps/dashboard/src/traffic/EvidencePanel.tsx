import { CATEGORY_LABEL, clock, errorText, STAGE_LABEL, STATUS_LABEL, timeAgo, type Incident } from '@raahi/shared';
import { useState } from 'react';
import { Icon } from '../components/icons';
import { api } from '../config';
import { groupOf, heard, MEANS, placeOf } from './facts';
import { StatusMark } from './StatusMark';

const HOUR = 3600000;
interface Props { incident: Incident; onBack(): void; onDecide(): void; onSaved(i: Incident, message: string): void }

/** Right panel: what was seen, what was decided, and what the drivers hear because of it. */
export function EvidencePanel({ incident: i, onBack, onDecide, onSaved }: Props) {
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
      <section className="part">
        <h2>Evidence</h2>
        <ul className="line">{[...i.evidence].sort((a, b) => b.at.localeCompare(a.at)).map((e, n) => <li key={n}><time dateTime={e.at}>{clock(e.at)}</time><span><b>{e.source}</b>, {timeAgo(e.at)}<small>{e.text}</small></span></li>)}</ul>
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
