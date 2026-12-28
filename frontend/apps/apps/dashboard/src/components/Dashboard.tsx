import { CATEGORY_LABEL, timeAgo, type Incident, type ReportStage } from '@raahi/shared';
import { useCallback, useMemo, useState } from 'react';
import { api } from '../config';
import { useMap, useScene } from './CityMap';
import { StageChip } from './icons';
import { ReviewPanel } from './ReviewPanel';
import { Card, Cols, Column, usePoll, useToast, Zoom } from './ui';

const newest = (i: Incident) => i.evidence.reduce((a, e) => (e.at > a ? e.at : a), i.evidence[0]?.at ?? '');
const STAGES: ReportStage[] = ['unverified', 'disagree', 'uncertain', 'partial', 'closed', 'reopened', 'open', 'over'];
type Show = 'all' | 'check' | 'limited' | 'free';
const SHOW: Record<Show, [string, (i: Incident) => boolean]> = { all: ['All', () => true], check: ['To check', i => i.needsReview], limited: ['Blocked', i => i.stage === 'closed' || i.stage === 'partial'], free: ['Open', i => i.stage === 'reopened' || i.stage === 'open'] };
/** Road reports: what was seen, and the decision. The operator and the authority decide. */
export function Dashboard() {
  const { data, setData, error, again } = usePoll(() => api.listIncidents(), 10000, []), [selected, setSelected] = useState(''), [show, setShow] = useState<Show>('all'), [type, setType] = useState<'' | Incident['category']>(''), [deciding, setDeciding] = useState(false), toast = useToast(), { map } = useMap();
  const incidents = data ?? [], queue = useMemo(() => incidents.filter(i => SHOW[show][1](i) && (!type || i.category === type)).sort((a, b) => Number(b.needsReview) - Number(a.needsReview) || newest(b).localeCompare(newest(a))), [data, show, type]);
  const all = incidents.filter(i => i.needsReview).length, waiting = queue.filter(i => i.needsReview), current = queue.find(i => i.id === selected) ?? queue[0], types = [...new Set(incidents.map(i => i.category))];
  const select = useCallback((id: string) => { setDeciding(false); setSelected(id); }, []);
  useScene(useMemo(() => ({ incidents, selected: current?.id ?? '', onPick: (kind: string, id: string) => { if (kind === 'incident') { setShow('all'); setType(''); select(id); } } }), [data, current?.id, select]));
  const pick = (i: Incident) => { select(i.id); map.focus(i.path[0]); };
  const next = () => { const i = waiting[(waiting.findIndex(x => x.id === current?.id) + 1) % waiting.length]; if (i) { pick(i); setDeciding(true); } };
  const last = (s: string) => { const t = incidents.flatMap(i => i.evidence.filter(e => e.source === s).map(e => e.at)).sort().at(-1); return t ? timeAgo(t) : null; };
  const sub = error ? (data ? 'Last known list' : 'Not available') : !data ? 'Loading' : !incidents.length ? 'None made yet' : all ? `${all} to check, ${incidents.length} in all` : `None to check, ${incidents.length} in all`;
  return <>{error && <p className="banner" role="alert">{error}{data && ' The list may be out of date.'}</p>}<Cols title={data && !error ? (all ? `${all} report${all === 1 ? '' : 's'} to check` : incidents.length ? 'No report to check' : 'No road reports') : 'Road reports'}>
    <Column side="left"><Card name="Road reports" sub={sub} icon="list">
      {error ? <button className="plain" onClick={() => void again()}>Try again</button> : waiting.length > 0 && <button className="main" onClick={next}>Check the next one ({waiting.length})</button>}
      {incidents.length > 0 && <div className="pick" role="group" aria-label="Which reports">{(Object.keys(SHOW) as Show[]).map(k => <button key={k} aria-pressed={show === k} onClick={() => { setShow(k); select(''); }}>{SHOW[k][0]}</button>)}</div>}
      {incidents.length > 6 && types.length > 1 && <label>Type<select value={type} onChange={e => { setType(e.target.value as typeof type); select(''); }}><option value="">All types</option>{types.map(t => <option key={t} value={t}>{CATEGORY_LABEL[t]}</option>)}</select></label>}
      <div className="queue">{queue.map(i => <button key={i.id} className="inc" aria-pressed={i.id === current?.id} onClick={() => pick(i)}><b>{i.road}</b>{i.stage && <StageChip stage={i.stage} />}<span className="soft">{CATEGORY_LABEL[i.category]}, {i.direction.toLowerCase()}, {timeAgo(newest(i))}</span></button>)}{data && !error && !queue.length && (incidents.length ? <p>No report matches. Choose “All”.</p> : <><p>Nobody has reported a road problem yet. Roads may still be blocked.</p><button className="plain" onClick={() => { location.hash = '/report'; }}>Report an incident</button></>)}</div></Card></Column>
    <Column side="right">
      {current && <section className="card review" aria-label="Evidence and decision"><ReviewPanel key={current.id} incident={current} deciding={deciding} setDeciding={setDeciding} onSaved={(i, m) => { setData(l => l && l.map(x => (x.id === i.id ? i : x))); setDeciding(false); toast(m); void again(); }} onConflict={async m => { await again(); setDeciding(false); toast(m); }} /></section>}
      {incidents.length > 1 && <Card name="All reports" sub={error ? 'Last known' : 'By state'} icon="road"><ul className="count">{STAGES.map(s => { const n = incidents.filter(i => i.stage === s).length; return n ? <li key={s}><StageChip stage={s} /><b>{n}</b></li> : null; })}</ul><dl className="facts">{([['Last app report', 'App report'], ['Last operator report', 'Operator'], ['Last authority notice', 'Authority notice']] as const).map(([t, s]) => last(s) && <div key={s} style={{ display: 'contents' }}><dt>{t}</dt><dd>{last(s)}</dd></div>)}</dl></Card>}
    </Column><Zoom /></Cols></>;
}
