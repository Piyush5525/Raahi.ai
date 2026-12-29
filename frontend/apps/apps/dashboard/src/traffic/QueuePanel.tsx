import { CATEGORY_LABEL, STATUS_LABEL, timeAgo, type Incident, type RoadStatus } from '@raahi/shared';
import type { ReactNode } from 'react';
import { StageChip } from '../components/icons';
import { groupOf, newest } from './facts';
import { StatusMark } from './StatusMark';

export interface Filter { group: RoadStatus | ''; type: Incident['category'] | ''; check: boolean }
export const NO_FILTER: Filter = { group: '', type: '', check: false };
export const matches = (i: Incident, f: Filter, query: string) =>
  (!f.group || groupOf(i) === f.group) && (!f.type || i.category === f.type) && (!f.check || i.needsReview)
  && `${i.road} ${i.junction} ${i.towards} ${CATEGORY_LABEL[i.category]}`.toLowerCase().includes(query.trim().toLowerCase());

const GROUPS: RoadStatus[] = ['closed', 'partial', 'uncertain', 'open'];
const SOURCES = [['App report', 'Last app report'], ['Operator', 'Last operator report'], ['Authority notice', 'Last authority notice']] as const;

interface Props {
  /** Null while the first answer is on its way. */
  all: Incident[] | null; queue: Incident[]; waiting: number; current?: string; error: string; filter: Filter;
  onFilter(f: Filter): void; onPick(i: Incident): void; onNext(): void; onRetry(): void;
  /** The ambulances on the road, below the reports. */
  cars?: ReactNode;
}
/** Left panel: how many wait, how many of each state, and the reports themselves. */
export function QueuePanel({ all, queue, waiting, current, error, filter, onFilter, onPick, onNext, onRetry, cars }: Props) {
  const list = all ?? [];
  return (
    <aside className="side left glass-panel in-l" aria-label="Road reports">
      <div className="howmany">
        <b>{all ? waiting : '–'}</b>
        <span><strong>{waiting === 1 ? 'report waits for you' : 'waiting for you'}</strong><small>{all ? `${list.length} report${list.length === 1 ? '' : 's'} in the city${error ? ', last known' : ''}` : error ? 'Not available' : 'Loading'}</small></span>
      </div>
      {error && <button className="plain" onClick={onRetry}>Try again</button>}
      {list.length > 0 && <Counts list={list} filter={filter} onFilter={onFilter} />}
      {waiting > 0 && !error && <button className="main onphone" onClick={onNext}>Review next ({waiting})</button>}
      {list.length > 0 && <h2>Review queue</h2>}
      {list.length > 0 && <Filters list={list} filter={filter} onFilter={onFilter} />}
      <div className="trips">{queue.map(i => <Report key={i.id} i={i} on={i.id === current} onPick={() => onPick(i)} />)}</div>
      {all && !error && !queue.length && (list.length ? <p>No report matches. Choose “All”.</p> : (
        <>
          <p>Nobody has reported a road problem yet. Roads may still be blocked.</p>
          <button className="plain" onClick={() => { location.hash = '/report'; }}>Report an incident</button>
        </>
      ))}
      {cars}
      {list.length > 0 && <Latest list={list} />}
    </aside>
  );
}

interface FilterProps { list: Incident[]; filter: Filter; onFilter(f: Filter): void }
/** How many reports of each state. A tap shows only those, another tap shows all again. */
function Counts({ list, filter, onFilter }: FilterProps) {
  return (
    <div className="counts" role="group" aria-label="Reports by state">
      {GROUPS.map(g => <button key={g} className={g} aria-pressed={filter.group === g} onClick={() => onFilter({ ...NO_FILTER, group: filter.group === g ? '' : g })}><b>{list.filter(i => groupOf(i) === g).length}</b>{STATUS_LABEL[g]}</button>)}
    </div>
  );
}

function Filters({ list, filter, onFilter }: FilterProps) {
  const types = [...new Set(list.map(i => i.category))], none = !filter.group && !filter.type && !filter.check;
  return (
    <div className="chips free" role="group" aria-label="Which reports">
      <button aria-pressed={none} onClick={() => onFilter(NO_FILTER)}>All</button>
      <button aria-pressed={filter.check} onClick={() => onFilter({ ...NO_FILTER, check: true })}>To check</button>
      {types.length > 1 && types.map(t => <button key={t} aria-pressed={filter.type === t} onClick={() => onFilter({ ...NO_FILTER, type: t })}>{CATEGORY_LABEL[t]}</button>)}
    </div>
  );
}

function Report({ i, on, onPick }: { i: Incident; on: boolean; onPick(): void }) {
  return (
    <button className="sub report" aria-pressed={on} onClick={onPick}>
      <StatusMark i={i} />
      <span>
        <b>{i.road}</b>
        <span className="quiet">{CATEGORY_LABEL[i.category]}, {i.direction.toLowerCase()}, {timeAgo(newest(i))}</span>
        {i.needsReview ? <span className="todo">{i.conflict ? 'New reports disagree' : 'Needs review'}</span> : i.stage && <StageChip stage={i.stage} />}
      </span>
    </button>
  );
}

/** When each kind of source was heard last. */
function Latest({ list }: { list: Incident[] }) {
  const last = (source: string) => list.flatMap(i => i.evidence.filter(e => e.source === source).map(e => e.at)).sort().at(-1);
  const rows = SOURCES.map(([source, name]) => [name, last(source)] as const).filter(([, at]) => at);
  if (!rows.length) return null;
  return <dl className="facts part2">{rows.map(([name, at]) => <div key={name} style={{ display: 'contents' }}><dt>{name}</dt><dd>{timeAgo(at!)}</dd></div>)}</dl>;
}
