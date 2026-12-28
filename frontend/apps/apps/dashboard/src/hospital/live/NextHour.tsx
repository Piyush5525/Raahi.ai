import { time } from '../../components/ui';
import type { Case } from '../care';
import { arrivesAt } from './facts';

/** The arrivals of the next hour on one line. Those that would cover each other share a sign. */
export function NextHour({ cases, current, onPick }: { cases: Case[]; current?: string; onPick(id: string): void }) {
  const now = Date.now(), soon = cases.flatMap(c => { const at = arrivesAt(c), share = at ? (Date.parse(at) - now) / 3600000 : 2; return at && share <= 1 ? [{ c, at, share: Math.max(0, share) }] : []; }).sort((a, b) => a.share - b.share);
  const groups: (typeof soon)[] = [];
  for (const x of soon) { const last = groups.at(-1); if (last && x.share - last[0].share < 0.2) last.push(x); else groups.push([x]); }
  return (
    <section className="nexthour glass-panel in-b" aria-label="Arrivals in the next hour">
      <div><h2>Next hour</h2><small>{soon.length ? `${soon.length} arrival${soon.length === 1 ? '' : 's'}, estimated` : 'No arrival worked out'}</small></div>
      <div className="scale">
        {[0, 15, 30, 45, 60].map(m => <span key={m} className="mark2" style={{ left: `${(m / 60) * 100}%` }}>{m ? time(new Date(now + m * 60000).toISOString()) : 'Now'}</span>)}
        {groups.map(g => {
          const { c, at, share } = g[0], on = g.some(x => x.c.id === current), urgent = g.some(x => x.c.priority === 'critical');
          return <button key={c.id} className={`arrive${urgent ? ' urgent' : ''}`} aria-pressed={on} style={{ left: `${share * 100}%` }} onClick={() => onPick(c.id)}><b>{g.length > 1 ? `${g.length} from ${time(at)}` : `${c.ambulance?.id}, ${time(at)}`}</b><i /></button>;
        })}
      </div>
    </section>
  );
}
