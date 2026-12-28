import { clock, type Figure } from '@raahi/shared';
import { time, usePoll } from '../components/ui';
import { server } from '../config';

const KIND = { live: 'Now', historical: 'From past records', static: 'Fixed records' } as const;
const DID: Record<string, string> = { create: 'Transfer requested', ambulance_registered: 'Ambulance registered', ambulance_changed: 'Ambulance changed', ambulance_retired: 'Ambulance taken out of service', location_sharing_on: 'Driver started to share the place', location_sharing_off: 'Driver stopped sharing the place', capacity_told: 'Hospital told what it can take', assign: 'Ambulance chosen', answer: 'Hospital answered', close: 'Road closed', reopen: 'Road opened again' };
const words = (s: string) => DID[s] ?? s.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
const WHO: Record<string, string> = { sending_hospital: 'Sending hospital', receiving_hospital: 'Receiving hospital', ambulance_service: 'Ambulance service', driver: 'Driver', operator: 'Operator', authority: 'Traffic authority', system: 'RAAHI' };
/** Only figures that are counted from records. What is not known says so and why: never a zero in its place. */
export function OverviewPage({ role }: { role: string }) {
  const { data, error, again } = usePoll(() => server.overview(), 10000, []), wide = ['operator', 'authority', 'ambulance_service'].includes(role);
  const tile = (f: Figure) => <li key={f.id} className={f.value === null ? 'none' : ''} data-figure={f.id}><span>{f.label}</span>{f.value === null ? <b className="unknown">Not known</b> : <b>{f.value.toLocaleString('en-IN')}</b>}<small>{f.why ? f.why.replace(/^./, c => c.toUpperCase()) : `${KIND[f.kind]}, from ${f.source}`}</small></li>;
  return <div className="page card"><div className="inner"><div className="inrow"><h2>Overview</h2>{data && <span className="soft small">{error ? 'Old figures, from ' : 'Counted at '}{time(data.figures[0]?.as_of)}</span>}</div>
    {error && <p className="err" role="alert">{error}{data && ' These are the last figures that came.'} <button className="link" onClick={() => void again()}>Try again</button></p>}{!data && !error && <p role="status">Loading</p>}
    {data && <><ul className="figures">{data.figures.map(tile)}</ul><h3>{wide ? 'Latest activity' : 'Latest activity in your transfers'}</h3><ul className="line">{data.recent.map((r, n) => <li key={n}><time dateTime={r.at}>{clock(r.at)}</time><span><b>{words(r.action)}</b><small>{WHO[r.by] ?? r.by}{r.case && `, ${r.case}`}</small></span></li>)}</ul>{!data.recent.length && <p>Nothing has happened yet.</p>}<p className="soft small">{data.hidden}</p></>}</div></div>;
}
