import { clock, type Incident } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { Icon } from '../components/icons';
import { useShell } from '../components/shell';
import { usePoll } from '../components/ui';
import { api } from '../config';
import { placeOf } from './facts';
import { StatusMark } from './StatusMark';

interface Entry { i: Incident; at: string; who: string; text: string; decision: boolean }
const entriesOf = (i: Incident): Entry[] => [
  ...i.evidence.map(e => ({ i, at: e.at, who: e.source, text: e.text, decision: false })),
  ...i.decisions.map(d => ({ i, at: d.at, who: d.reviewer, text: d.text, decision: true })),
];
const day = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });

/** Every report and decision that the server still lists, the newest first. */
export function ActivityLog() {
  const { data, error } = usePoll(() => api.listIncidents(), 15000, []), { setAction } = useShell();
  const [only, setOnly] = useState(false), [query, setQuery] = useState('');
  const all = useMemo(() => (data ?? []).flatMap(entriesOf).sort((a, b) => b.at.localeCompare(a.at)), [data]);
  const rows = all.filter(e => (!only || e.decision) && `${e.i.road} ${e.i.junction} ${e.who} ${e.text}`.toLowerCase().includes(query.trim().toLowerCase()));
  const waiting = (data ?? []).filter(i => i.needsReview).length, today = day(new Date().toISOString());
  useEffect(() => { setAction(waiting ? { text: `Review next (${waiting})`, run: () => { location.hash = '/roads'; } } : null); return () => setAction(null); }, [waiting, setAction]);
  return (
    <div className="page card log">
      <div className="inner">
        <div><h2>Activity log</h2><p className="lead">Every report and decision, with who sent it and when.</p></div>
        <div className="tools">
          <div className="chips" role="group" aria-label="What to show"><button aria-pressed={!only} onClick={() => setOnly(false)}>Everything</button><button aria-pressed={only} onClick={() => setOnly(true)}>Decisions only</button></div>
          <label className="seek"><span className="vh">Find a road</span><Icon name="search" /><input type="search" placeholder="Find a road or a word" value={query} onChange={e => setQuery(e.target.value)} /></label>
        </div>
        {error && <p className="err" role="alert">{error}{data && ' Showing the last update.'}</p>}
        <ul className="entries">
          {rows.map((e, n) => (
            <li key={n} className={e.decision ? 'decided' : undefined}>
              <time dateTime={e.at}>{clock(e.at)}{day(e.at) !== today && <small>{day(e.at)}</small>}</time>
              <StatusMark i={e.i} />
              <span className="road"><b>{e.i.road}</b><small>{placeOf(e.i)}</small></span>
              <span className="did"><b>{e.who}{e.decision && ' decided'}</b><small>{e.text}</small></span>
            </li>
          ))}
        </ul>
        {data && !rows.length && <p className="empty">{all.length ? 'Nothing matches.' : 'No road reports and no decisions yet.'}</p>}
        {!data && !error && <p role="status">Loading</p>}
      </div>
    </div>
  );
}
