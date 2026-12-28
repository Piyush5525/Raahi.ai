import { CATEGORY_LABEL, clock, ROAD_STATUSES, timeAgo, type Incident } from '@raahi/shared';
import { useCallback, useMemo, useState } from 'react';
import { api } from '../config';
import { useMap, useScene } from './CityMap';
import { StatusChip } from './icons';
import { ReviewPanel } from './ReviewPanel';
import { Card, Cols, Column, usePoll, useToast, Zoom } from './ui';

const newest = (i: Incident) => i.evidence.reduce((a, e) => (e.at > a ? e.at : a), i.evidence[0]?.at ?? '');
/** Road reports: what was seen, and the decision. The operator and the authority decide. */
export function Dashboard() {
  const { data, setData, error, again } = usePoll(() => api.listIncidents(), 10000, []), [selected, setSelected] = useState(''), [filter, setFilter] = useState<'all' | Incident['category']>('all'), [deciding, setDeciding] = useState(false), toast = useToast(), { map } = useMap();
  const incidents = data ?? [], waiting = incidents.filter(i => i.needsReview), current = incidents.find(i => i.id === selected) ?? incidents[0];
  const queue = useMemo(() => incidents.filter(i => filter === 'all' || i.category === filter).sort((a, b) => Number(b.needsReview) - Number(a.needsReview)), [data, filter]);
  const select = useCallback((id: string) => { setDeciding(false); setSelected(id); }, []);
  useScene(useMemo(() => ({ incidents, selected: current?.id ?? '', onPick: (kind: string, id: string) => { if (kind === 'incident') select(id); } }), [data, current?.id, select]));
  const pick = (i: Incident) => { select(i.id); map.focus(i.path[0]); };
  const next = () => { const i = waiting[(waiting.findIndex(x => x.id === current?.id) + 1) % waiting.length]; if (i) { pick(i); setDeciding(true); } };
  const last = (s: string) => { const t = incidents.flatMap(i => i.evidence.filter(e => e.source === s).map(e => e.at)).sort().at(-1); return t ? timeAgo(t) : 'None yet'; };
  return <>{error && <p className="banner" role="alert">{error}{data && ' Showing the last update.'}</p>}<Cols title={data ? `${waiting.length} reports to review` : 'Road reports'}>
    <Column side="left"><Card name="Review queue" sub={data ? `${waiting.length} to review` : 'Loading'} icon="list">
      <button className="main" disabled={!waiting.length} onClick={next}>{waiting.length ? `Review next (${waiting.length})` : 'All reviewed'}</button>
      <div className="pick">{([['all', 'All'], ['crash', 'Accident'], ['congestion', 'Traffic'], ['blockage', 'Blocked']] as const).map(([v, t]) => <button key={v} aria-pressed={filter === v} onClick={() => setFilter(v)}>{t}</button>)}</div>
      <div className="queue">{queue.map(i => <button key={i.id} className="inc" aria-pressed={i.id === current?.id} onClick={() => pick(i)}><b>{i.road}</b><StatusChip status={i.status} text={i.needsReview ? `${i.status[0].toUpperCase() + i.status.slice(1)}, needs review` : undefined} /><span className="soft">{CATEGORY_LABEL[i.category]}, {i.direction.toLowerCase()}, {timeAgo(newest(i))}</span></button>)}{data && !queue.length && <p>{incidents.length ? 'Nothing here. Choose All to see every report.' : 'No road reports right now.'}</p>}</div></Card></Column>
    <Column side="right">
      {current && <section className="card review" aria-label="Evidence and decision"><ReviewPanel key={current.id} incident={current} deciding={deciding} setDeciding={setDeciding} onSaved={(i, m) => { setData(l => l && l.map(x => (x.id === i.id ? i : x))); setDeciding(false); toast(m); void again(); }} onConflict={async m => { await again(); setDeciding(false); toast(m); }} /></section>}
      <Card name="Road status" sub="Current decisions" icon="road"><div className="bars">{ROAD_STATUSES.map(s => { const n = incidents.filter(i => i.status === s).length; return <div key={s}><StatusChip status={s} /><span className="track"><i className={s} style={{ width: `${(n / Math.max(1, incidents.length)) * 100}%` }} /></span><b>{n}</b></div>; })}</div></Card>
      <Card name="Sources" sub={`Checked ${clock()}`} icon="feed"><dl className="facts"><dt>Driver reports</dt><dd>{last('App report')}</dd><dt>Operators</dt><dd>{last('Operator')}</dd><dt>Authority notices</dt><dd>{last('Authority notice')}</dd></dl></Card>
    </Column><Zoom /></Cols></>;
}
