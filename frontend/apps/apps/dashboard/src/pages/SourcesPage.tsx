import { useState } from 'react';
import { time, usePoll, useRun } from '../components/ui';
import { server } from '../config';

const TONE: Record<string, string> = { working: 'good', refused: 'critical', unavailable: 'critical', 'no key': 'urgent', 'not permitted': 'urgent', busy: 'urgent' };
/** Every outside source: what it is used for, whether it works, and what it may not be used for. */
export function SourcesPage({ role }: { role: string }) {
  const { data, error, again } = usePoll(() => server.providers(), 30000, []), { busy, error: bad, run } = useRun(), [asked, setAsked] = useState(''), may = role === 'operator' || role === 'authority';
  return <div className="page card"><div className="inner"><h2>Where the data comes from</h2><p>What RAAHI gets from outside, and what it is not allowed to do with it. This is a prototype: nothing here may guide an emergency drive.</p>{error && <p className="err" role="alert">{error}</p>}{!data && !error && <p role="status">Loading</p>}
    <div className="sources">{data?.providers.map(p => <section key={p.id} aria-label={p.name}><div className="inrow"><h3>{p.name}</h3><span className={`tag ${TONE[p.state] ?? ''}`}>{p.state.replace(/^./, c => c.toUpperCase())}</span></div><p>{p.use.replace(/^./, c => c.toUpperCase())}.</p><p className="soft small">Traffic: {p.traffic}. {p.limits}</p>
      {p.last && <p className="soft small">Last answer {time(p.last.at)}{p.last.why && `: ${p.last.why}`}.</p>}{p.used_today !== null && <p className="soft small">Asked today: {p.used_today} of at most {p.per_day}.</p>}{may && p.can_check && <button className="plain" disabled={busy} onClick={() => { setAsked(p.id); void run(async () => { await server.checkProvider(p.id); await again(); }); }}>{busy && asked === p.id ? 'Asking' : 'Ask it once now'}</button>}{asked === p.id && bad && <p className="err" role="alert">{bad}</p>}</section>)}</div>
    {data && <><h3>Reports of accidents and closures</h3><ul className="docs">{data.incident_sources.map(s => <li key={s.id}><span><b>{s.name}</b><small>{s.why.replace(/^./, c => c.toUpperCase())}</small></span><span className={`tag ${TONE[s.state] ?? ''}`}>{s.state.replace(/^./, c => c.toUpperCase())}</span></li>)}</ul></>}</div></div>;
}
