import { useState } from 'react';
import { server } from '../../config';
import type { Case } from '../care';
import type { Part } from '../CaseForms';

const SOME = 3, ROUND = 125.7;
/** What the receiving hospital prepares. What is not ready comes first. */
export function Readiness({ c, mine, busy, act, bar }: Part & { mine: boolean; bar: boolean }) {
  const [all, setAll] = useState(false), list = [...(c.checklist ?? [])].sort((a, b) => Number(a.status === 'ready') - Number(b.status === 'ready'));
  const ready = list.filter(x => x.status === 'ready').length, left = list.length - ready, share = ready / list.length, seen = all ? list : list.slice(0, bar ? 5 : SOME);
  return (
    <section className="ready" aria-label={mine ? 'Prepare' : `${c.receiving_hospital?.name} is preparing`}>
      <div className="readyhead">
        {!bar && <svg width="50" height="50" viewBox="0 0 50 50" role="img" aria-label={`${ready} of ${list.length} ready`}><circle cx="25" cy="25" r="20" /><circle className="ring" cx="25" cy="25" r="20" strokeDasharray={`${share * ROUND} ${ROUND * 2}`} transform="rotate(-90 25 25)" opacity={ready ? 1 : 0} /></svg>}
        <span><h2>{ready} of {list.length} things ready</h2><small>{left ? `${left} left before the patient arrives` : 'Everything is ready'}{mine ? '' : `, marked by ${c.receiving_hospital?.name}`}</small></span>
      </div>
      {bar && <span className="progress"><i className="meter" style={{ width: `${share * 100}%` }} /></span>}
      {seen.map(x => (
        <label key={x.id}>
          <input type="checkbox" checked={x.status === 'ready'} disabled={!mine || busy} onChange={() => act(() => server.checklist(c.id, x.id, x.status === 'ready' ? 'not_started' : 'ready'), 'Saved')} />
          <span>{x.label.en}{x.status === 'arranging' ? <small className="due">Being arranged</small> : x.who && <small>{x.who}</small>}</span>
        </label>
      ))}
      {list.length > seen.length || all ? <button className="link" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${list.length}`}</button> : null}
    </section>
  );
}
