import { toLine, type Incident, type LngLat, type MovingAmbulance } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { useShell } from '../components/shell';
import { Cols, usePoll, useToast, Zoom } from '../components/ui';
import { api } from '../config';
import { DecideForm } from './DecideForm';
import { EvidencePanel } from './EvidencePanel';
import { waitingFirst } from './facts';
import { MovingList } from './MovingList';
import { matches, NO_FILTER, QueuePanel, type Filter } from './QueuePanel';
import { useMoving } from './useMoving';

/** Road reports: what was seen, and the decision. The operator and the authority decide. */
export function RoadsPage() {
  const { data, setData, error, again } = usePoll(() => api.listIncidents(), 10000, []);
  const { map, config } = useMap(), { moving, error: noCars } = useMoving(config ? config.mode === 'demo' : undefined), [car, setCar] = useState(''), { query, setQuery, setAction } = useShell(), toast = useToast();
  const [selected, setSelected] = useState(''), [opened, setOpened] = useState(false), [deciding, setDeciding] = useState(false), [filter, setFilter] = useState<Filter>(NO_FILTER);

  const all = useMemo(() => [...(data ?? [])].sort(waitingFirst), [data]);
  const queue = useMemo(() => all.filter(i => matches(i, filter, query)), [all, filter, query]);
  const waiting = all.filter(i => i.needsReview), current = queue.find(i => i.id === selected) ?? queue[0];

  const select = useCallback((id: string) => { setDeciding(false); setSelected(id); setOpened(true); }, []);
  // a report that ended says nothing about the road: it is only on the map while someone reads it, and never as an open road
  const shown = useMemo(() => all.filter(i => i.stage !== 'over' || i.id === (opened ? current?.id : '')).map(i => (i.stage === 'over' ? { ...i, status: 'uncertain' as const } : i)), [all, current?.id, opened]);
  useScene(useMemo(() => ({
    incidents: shown, selected: current?.id ?? '', trips: (moving ?? []).map(a => tripOf(a, a.ambulance === car)),
    onPick: (kind: string, id: string) => { if (kind === 'trip') setCar(id); if (kind === 'incident') { setFilter(NO_FILTER); setQuery(''); select(id); } },
  }), [shown, current?.id, select, setQuery, moving, car]));
  const show = (a: MovingAmbulance) => { setCar(a.ambulance); const line = toLine(a.coords), at = placeOf(a); if (line.length || at) map.fit([...line, ...(at ? [at] : [])]); };
  const pick = (i: Incident) => { select(i.id); map.focus(i.path[0]); };
  // the first look shows every report, clear of the bars; after that the map stays where the person put it
  const looked = useRef(false);
  useEffect(() => { if (looked.current || opened || !shown.length) return; looked.current = true; const t = setTimeout(() => map.fit(shown.map(i => i.path[0])), 60); return () => clearTimeout(t); }, [shown, opened, map]);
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
        <QueuePanel all={data ? all : null} queue={queue} waiting={waiting.length} current={current?.id} error={error} filter={filter} onFilter={f => { setFilter(f); setSelected(''); setOpened(false); }} onPick={pick} onNext={next} onRetry={() => void again()} cars={<MovingList moving={moving} error={noCars} chosen={car} onPick={show} />} />
        {current && (
          <aside className="side right fit glass-panel in-r" key={current.id} aria-label="Evidence and decision">
            {deciding
              ? <DecideForm incident={current} onCancel={() => setDeciding(false)} onSaved={saved} onConflict={conflict} />
              : <EvidencePanel incident={current} onWay={moving && config?.mode !== 'demo' ? moving.filter(a => a.reports.includes(current.id)).map(a => a.ambulance) : null} onBack={() => setOpened(false)} onDecide={() => setDeciding(true)} onSaved={saved} />}
          </aside>
        )}
        <Zoom />
      </Cols>
    </>
  );
}

const placeOf = (a: MovingAmbulance): LngLat | null => a.position && [a.position.lon, a.position.lat];
function tripOf(a: MovingAmbulance, on: boolean) {
  const line = toLine(a.coords), at = placeOf(a), old = !!a.position?.stale;
  return { id: a.ambulance, line, at, to: line.at(-1) ?? at ?? ([0, 0] as LngLat), label: `${a.ambulance}${old ? ', old position' : ''}`, on, urgent: false, old, big: a.eta ? `${Math.max(1, Math.round(a.eta.minutes))} min` : a.ambulance, small: old ? 'old position' : a.eta ? a.ambulance : '' };
}
