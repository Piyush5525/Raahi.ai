import { time } from '../components/ui';
import { running, type Case } from './care';
import { arrivesAt } from './live/facts';
import { needs, Status, Urgent } from './parts';

/** The transfers in rows. On a phone every row becomes a card. */
export function PatientTable({ rows, role, onOpen, onRecord }: { rows: Case[]; role: string; onOpen(c: Case): void; onRecord(c: Case): void }) {
  // why the patient is moved is told to the two hospitals only
  const medical = role !== 'ambulance_service';
  return (
    <div className="rows" tabIndex={0} role="group" aria-label="Transfers">
      <table>
        <thead><tr><th>Patient</th><th>{medical ? 'Problem' : 'Needs'}</th><th>Urgency</th><th>Moving</th><th>Status</th><th>Arrives</th><th>Record</th></tr></thead>
        <tbody>
          {rows.map(c => (
            <tr key={c.id}>
              <td className="c-who"><b>{c.patient_code}</b><small>Started {time(c.created_at)}</small></td>
              <td className="c-why">{(medical && c.referral?.reason) || needs(c)}</td>
              <td className="c-how"><Urgent c={c} /></td>
              <td className="c-way"><b>{moving(c, role)}</b><small>{c.ambulance ? `Ambulance ${c.ambulance.id}` : 'No ambulance chosen'}</small></td>
              <td className="c-now"><Status c={c} /></td>
              <td className="c-when"><Arrives c={c} /></td>
              <td className="c-go">{running(c) && <button className="plain" aria-label={`Open ${c.patient_code}`} onClick={() => onOpen(c)}>Open</button>}<button className="plain" aria-label={`Record of ${c.patient_code}`} onClick={() => onRecord(c)}>Record</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The other end of the way, as this person sees it. */
function moving(c: Case, role: string) {
  const from = c.sending_hospital?.name ?? 'Not known', to = c.receiving_hospital?.name ?? 'Not known';
  return role === 'receiving_hospital' ? `From ${from}` : role === 'sending_hospital' ? `To ${to}` : `${from} to ${to}`;
}

function Arrives({ c }: { c: Case }) {
  const at = arrivesAt(c);
  if (at) return <><strong>{time(at)}</strong><small>estimate</small></>;
  if (c.closed_at) return <><strong>{time(c.closed_at)}</strong><small>ended</small></>;
  return <strong className="unset">{c.driver_step === 'reached_hospital' || c.status === 'waiting_for_confirmation' ? 'Arrived' : 'No time yet'}</strong>;
}
