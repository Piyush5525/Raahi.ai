import type { Raw } from '@raahi/shared';
import { AmbulancePicture } from '../components/shell';
import { PRIORITY, TYPE } from './care';
import { needsOf, type Form } from './SendForm';

interface Props { step: number; form: Form; from: string; hospital?: Raw.ShortlistHospital }

/** The blue panel beside the form: what is known so far. */
export function SendSide({ step, form: f, from, hospital }: Props) {
  const first: [string, string][] = [['Leaving from', from], ['Who sees the medical details', 'You and the hospital you choose'], ['The ambulance', 'The ambulance service chooses it']];
  const later: [string, string][] = [
    ['Going to', hospital?.name ?? 'Not chosen yet'], ['Estimate for an ordinary car', hospital?.estimate ? `About ${Math.round(hospital.estimate.minutes)} min` : ''],
    ['Urgency', f.priority && PRIORITY[f.priority]], ['They should have', needsOf(f)], ['Ambulance', f.ambulance_type && TYPE[f.ambulance_type]],
  ];
  return (
    <aside className="blue">
      <AmbulancePicture className="drive" />
      <h3>{step ? 'Your choice' : 'Before you start'}</h3>
      <dl>{(step ? later : first).filter(([, text]) => text).map(([name, text]) => <div key={name}><dt>{name}</dt><dd>{text}</dd></div>)}</dl>
    </aside>
  );
}
