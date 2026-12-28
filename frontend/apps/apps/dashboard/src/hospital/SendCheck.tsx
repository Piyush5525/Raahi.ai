import type { Raw } from '@raahi/shared';
import { AGE, PRIORITY, TYPE } from './care';
import { needsOf, type Form } from './SendForm';

/** Everything that will be sent, and the tick of the staff. */
export function SendCheck({ form: f, hospital, checked, onCheck }: { form: Form; hospital?: Raw.ShortlistHospital; checked: boolean; onCheck(on: boolean): void }) {
  const rows: [string, string | undefined | ''][] = [
    ['Urgency', f.priority && PRIORITY[f.priority]], ['Problem', f.reason], ['Age', AGE[f.age_group]], ['Needs', needsOf(f)], ['Ambulance', f.ambulance_type && TYPE[f.ambulance_type]],
    ['To', hospital && `${hospital.name}${hospital.estimate ? `, about ${Math.round(hospital.estimate.minutes)} min` : ''}`], ['Contact', f.contact_person], ['Note', f.note],
  ];
  return (
    <>
      <dl className="lines">{rows.filter(([, text]) => text).map(([name, text]) => <div key={name}><dt>{name}</dt><dd>{text}</dd></div>)}</dl>
      <label className="tick"><input type="checkbox" checked={checked} onChange={e => onCheck(e.target.checked)} />I checked this. It has no name, phone number or ID number.</label>
    </>
  );
}
