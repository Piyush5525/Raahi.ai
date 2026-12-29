import type { Raw } from '@raahi/shared';
import { AGE, PRIORITY, TYPE } from './care';
import { needsOf, type Form } from './SendForm';

/** Everything that will be sent, and the tick of the staff. */
export function SendCheck({ form: f, hospital, filled, checked, onCheck }: { form: Form; hospital?: Raw.ShortlistHospital; /** Fields that the note reader filled in. */ filled: string[]; checked: boolean; onCheck(on: boolean): void }) {
  const rows: [string, string | undefined | '', string?][] = [
    ['Urgency', f.priority && PRIORITY[f.priority]], ['Problem', f.reason, 'reason'], ['Age', AGE[f.age_group], 'age_group'], ['Needs', needsOf(f), 'needs'], ['Ambulance', f.ambulance_type && TYPE[f.ambulance_type], 'ambulance_type'],
    ['To', hospital && `${hospital.name}${hospital.estimate ? `, about ${Math.round(hospital.estimate.minutes)} min` : ''}`], ['Contact', f.contact_person, 'contact_person'], ['Note', f.note, 'note'],
  ];
  return (
    <>
      <dl className="lines">{rows.filter(([, text]) => text).map(([name, text, field]) => <div key={name}><dt>{name}</dt><dd>{text}{field && filled.includes(field) && <span className="byai">AI</span>}</dd></div>)}</dl>
      {filled.length > 0 && <p className="note">The AI filled in the lines marked “AI” from your note. Compare them with the patient’s papers.</p>}
      <label className="tick"><input type="checkbox" checked={checked} onChange={e => onCheck(e.target.checked)} />I checked this. It has no name, phone number or ID number.</label>
    </>
  );
}
