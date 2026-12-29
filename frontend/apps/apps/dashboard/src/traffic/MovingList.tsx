import type { MovingAmbulance } from '@raahi/shared';
import { Icon } from '../components/icons';
import { ago, km } from '../components/ui';

/** The ambulances on the road, each with its time and the reports on its way. */
export function MovingList({ moving, error, chosen, onPick }: { moving: MovingAmbulance[] | null; error: string; chosen: string; onPick(a: MovingAmbulance): void }) {
  if (!moving) return error ? <p className="err" role="alert">{error}</p> : null;
  return (
    <section className="onroad" aria-label="Ambulances on the road">
      <h2>On the road now <span className="tag">{moving.length}</span></h2>
      {!moving.length && <p className="quiet">No ambulance has a job right now.</p>}
      {moving.map(a => (
        <button key={a.ambulance} className="sub report" aria-pressed={a.ambulance === chosen} onClick={() => onPick(a)}>
          <span className="vehicle" aria-hidden="true"><Icon name="ambulance" /></span>
          <span>
            <b>{a.ambulance}</b>
            <span className="quiet">{a.to === 'pickup' ? 'To the pickup, ' : a.place && 'To '}{a.place}{a.eta && `. About ${Math.max(1, Math.round(a.eta.minutes))} min, ${km(a.eta.distance_m)}`}</span>
            <span className="quiet">{!a.position ? 'Position not known' : a.position.stale ? `Old position, seen ${ago(a.position.age_s)}` : `Seen ${ago(a.position.age_s)}`}</span>
            {a.reports.length > 0 && <span className="todo">{a.reports.length === 1 ? '1 road report' : `${a.reports.length} road reports`} on its way</span>}
          </span>
        </button>
      ))}
    </section>
  );
}
