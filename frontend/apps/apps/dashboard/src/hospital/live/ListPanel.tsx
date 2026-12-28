import type { Raw } from '@raahi/shared';
import { useEffect, useState } from 'react';
import { useMap } from '../../components/CityMap';
import { ago } from '../../components/ui';
import type { Layer } from '../../model/engine';
import { stage, TYPE, type Case } from '../care';
import { Urgent, where } from '../parts';
import { arrived, DUE, minutesOf, stepsDone } from './facts';

export type Side = 'coming' | 'leaving' | 'all';
export const WORDS: Record<Side, { count: string; none: string }> = {
  coming: { count: 'coming to you', none: 'Nothing is coming. Patients sent to you appear here.' },
  leaving: { count: 'leaving you', none: 'No transfer is running. Choose “Send a patient” to start one.' },
  all: { count: 'running now', none: 'No transfer is running.' },
};
interface Fleet { data: Raw.FleetAmbulance[] | null; error: string }
interface Props { side: Side; /** Null while the first answer is on its way. */ cases: Case[] | null; total: number; current?: string; error: string; updated: number; live: boolean; fleet: Fleet | null; onPick(c: Case): void; onFollow?: () => void }

/** Left panel: how many, one card for each, and what the map shows. */
export function ListPanel({ side, cases, total, current, error, updated, live, fleet, onPick, onFollow }: Props) {
  const chosen = cases?.find(c => c.id === current);
  return (
    <aside className="side left glass-panel in-l" aria-label="Transfers">
      <div className="howmany"><b>{cases ? total : '–'}</b><span><strong>{WORDS[side].count}</strong><Updated at={updated} live={live} error={error} /></span></div>
      {onFollow && chosen?.ambulance && <button className="link followlink" onClick={onFollow}>Follow {chosen.ambulance.id}</button>}
      <div className="trips">{cases?.map(c => <TripCard key={c.id} c={c} side={side} on={c.id === current} onPick={() => onPick(c)} />)}</div>
      {!cases && <p role="status">{error ? 'The transfers could not be loaded.' : 'Loading the transfers'}</p>}
      {cases && !cases.length && <p>{total ? 'No transfer matches your search.' : WORDS[side].none}</p>}
      {fleet && <FleetList fleet={fleet} />}
      <MapSwitches />
    </aside>
  );
}

function Updated({ at, live, error }: { at: number; live: boolean; error: string }) {
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick(n => n + 1), 5000); return () => clearInterval(t); }, []);
  if (!at) return <small>{error ? 'Not available' : 'Loading'}</small>;
  return <small>{error || !live ? 'Last update' : 'Updated'} {ago(Math.max(0, (Date.now() - at) / 1000))}</small>;
}

function TripCard({ c, side, on, onPick }: { c: Case; side: Side; on: boolean; onPick(): void }) {
  const { done, of } = stepsDone(c), due = c.next_action && DUE[c.next_action], time = arrived(c) ? 'Here' : minutesOf(c);
  const route = side === 'coming' ? `from ${c.sending_hospital?.name}` : side === 'leaving' ? `to ${c.receiving_hospital?.name}` : `${c.sending_hospital?.name} to ${c.receiving_hospital?.name}`;
  return (
    <button className="sub trip" aria-pressed={on} onClick={onPick}>
      <span className="inrow"><b className="big">{time ?? c.patient_code}</b><Urgent c={c} /></span>
      {time && <b>{c.patient_code}</b>}
      <span className="quiet">{c.ambulance ? `${c.ambulance.id} ${route}` : route.replace(/^./, x => x.toUpperCase())}</span>
      <span className="quiet">{stage(c)[0]}{c.position?.stale ? ', old position' : ''}</span>
      {due && <span className="due small">{due}</span>}
      {done > 0 && <span className="progress" role="img" aria-label={`Step ${done} of ${of}`}><i className="meter" style={{ width: `${(done / of) * 100}%` }} /></span>}
    </button>
  );
}

function FleetList({ fleet }: { fleet: Fleet }) {
  const list = fleet.data ?? [];
  return (
    <section className="part">
      <h2>Ambulances</h2>
      <p className="quiet">{fleet.data ? (list.length ? `${list.filter(a => a.free).length} of ${list.length} free` : 'None registered') : fleet.error ? 'Not available' : 'Loading'}</p>
      <ul className="fleet">{list.map(a => (
        <li key={a.id}><span><b>{a.id}</b><small>{a.driver_name}, {TYPE[a.type].toLowerCase()}</small><small className={a.tracking?.state === 'live' ? 'okay' : 'due'}>{where(a)}</small></span><span className={`tag ${a.free ? 'good' : ''}`}>{a.free ? 'Free' : 'Busy'}</span></li>
      ))}</ul>
      {fleet.data && !list.length && <><p>Register an ambulance before you assign a transfer.</p><button className="plain" onClick={() => { location.hash = '/ambulances'; }}>Register an ambulance</button></>}
      {fleet.error && <p className="err">{fleet.error}</p>}
    </section>
  );
}

const SWITCHES: [Layer, string][] = [['ambulances', 'Ambulances'], ['routes', 'Route and its traffic'], ['hospitals', 'Other hospitals']];
function MapSwitches() {
  const { layers, setLayer } = useMap();
  return (
    <section className="part">
      <h2>On the map</h2>
      {SWITCHES.map(([l, name]) => <button key={l} className="layer" role="switch" aria-checked={layers[l]} onClick={() => setLayer(l, !layers[l])}><span>{name}</span><i /></button>)}
    </section>
  );
}
