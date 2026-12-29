import { Tip, usePoll } from '../components/ui';
import { server } from '../config';

/** An average of fewer says more about one bad day than about the service. */
const ENOUGH = 5;
const NAME: Record<string, string> = { total: 'Whole transfer' };
const name = (k: string) => NAME[k] ?? k.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
const text = (m: number) => (m < 1 ? 'under 1 min' : m < 90 ? `${Math.round(m)} min` : `${(m / 60).toFixed(1)} h`);

/** How long each part of the finished transfers took. Counted from the records only, never estimated. */
export function AverageTimes() {
  const { data, error } = usePoll(() => server.times(), 60000, []);
  if (error && !data) return <section className="glass-panel averages in-b"><h3>Average times</h3><p className="err" role="alert">{error}</p></section>;
  if (!data) return null;
  const real = data.real, practice = data.simulated.cases, parts = Object.entries(real.average_minutes).filter(([k]) => k !== 'total');
  return (
    <section className="glass-panel averages in-b" aria-label="Average times">
      <h3>Average times <Tip about="how these times are worked out">From the finished transfers of your side, as people confirmed each step. Simulated drives are left out. It does not say that time was saved.</Tip></h3>
      {real.cases < ENOUGH ? <p className="quiet">Shown after {ENOUGH} finished transfers. So far: {real.cases || 'none'}.{practice > 0 && ` ${practice} simulated ${practice === 1 ? 'one is' : 'ones are'} not counted.`}</p> : (
        <>
          <p className="quiet">From {real.cases} finished transfers</p>
          <dl className="bars">
            {parts.map(([k, m]) => <div key={k} className={k === real.slowest ? 'slowest' : undefined}><dt>{name(k)}{k === real.slowest && <small> takes longest</small>}</dt><dd><i style={{ width: `${Math.max(3, (m / Math.max(...parts.map(p => p[1]))) * 100)}%` }} /><b>{text(m)}</b></dd></div>)}
          </dl>
          {real.average_minutes.total !== undefined && <p><b>{text(real.average_minutes.total)}</b> for the whole transfer</p>}
        </>
      )}
    </section>
  );
}
