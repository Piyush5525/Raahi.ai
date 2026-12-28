import type { Incident } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { useShell } from '../components/shell';
import { Cols, usePoll, useToast, Zoom } from '../components/ui';
import { api } from '../config';
import { DecideForm } from './DecideForm';
import { EvidencePanel } from './EvidencePanel';
import { waitingFirst } from './facts';
import { matches, NO_FILTER, QueuePanel, type Filter } from './QueuePanel';

/** Road reports: what was seen, and the decision. The operator and the authority decide. */
export function RoadsPage() {
  const { data, setData, error, again } = usePoll(() => api.listIncidents(), 10000, []);
  const { map } = useMap(), { query, setQuery, setAction } = useShell(), toast = useToast();
  const [selected, setSelected] = useState(''), [opened, setOpened] = useState(false), [deciding, setDeciding] = useState(false), [filter, setFilter] = useState<Filter>(NO_FILTER);

  const all = useMemo(() => [...(data ?? [])].sort(waitingFirst), [data]);
  const queue = useMemo(() => all.filter(i => matches(i, filter, query)), [all, filter, query]);
  const waiting = all.filter(i => i.needsReview), current = queue.find(i => i.id === selected) ?? queue[0];

  const select = useCallback((id: string) => { setDeciding(false); setSelected(id); setOpened(true); }, []);
  useScene(useMemo(() => ({
    incidents: all, selected: current?.id ?? '',
    onPick: (kind: string, id: string) => { if (kind === 'incident') { setFilter(NO_FILTER); setQuery(''); select(id); } },
  }), [all, current?.id, select, setQuery]));
  const pick = (i: Incident) => { select(i.id); map.focus(i.path[0]); };
  const next = () => {
    const i = waiting[(waiting.findIndex(x => x.id === current?.id) + 1) % waiting.length];
    if (!i) return;
    setFilter(NO_FILTER); setQuery(''); pick(i); setDeciding(true);
  };
  // the button in the bar at the top always does what `next` would do now
  const latest = useRef(next), count = error ? 0 : waiting.length;
  latest.current = next;
  useEffect(() => { setAction(count ? { text: `Review next (${count})`, run: () => latest.current() } : null); }, [count, setAction]);
  useEffect(() => () => setAction(null), [setAction]);
  useEffect(() => { document.querySelector('.cols > .sheet')?.scrollTo(0, 0); }, [opened, deciding, current?.id]);

  const saved = (i: Incident, message: string) => { setData(l => l && l.map(x => (x.id === i.id ? i : x))); setDeciding(false); toast(message); void again(); };
  const conflict = async (message: string) => { await again(); setDeciding(false); toast(message); };
  const detail = !!current && opened;
  const title = detail ? (deciding ? 'Your decision' : 'Road report') : !data || error ? 'Road reports' : waiting.length ? `${waiting.length} waiting for you` : all.length ? 'No report to check' : 'No road reports';
  return (
    <>
      {error && <p className="banner" role="alert">{error}{data && ' The list may be out of date.'}</p>}
      <Cols title={title} data-show={detail ? 'case' : 'list'}>
        <QueuePanel all={data ? all : null} queue={queue} waiting={waiting.length} current={current?.id} error={error} filter={filter} onFilter={f => { setFilter(f); setSelected(''); setOpened(false); }} onPick={pick} onNext={next} onRetry={() => void again()} />
        {current && (
          <aside className="side right fit glass-panel in-r" key={current.id} aria-label="Evidence and decision">
            {deciding
              ? <DecideForm incident={current} onCancel={() => setDeciding(false)} onSaved={saved} onConflict={conflict} />
              : <EvidencePanel incident={current} onBack={() => setOpened(false)} onDecide={() => setDeciding(true)} onSaved={saved} />}
          </aside>
        )}
        <Zoom />
      </Cols>
    </>
  );
}
