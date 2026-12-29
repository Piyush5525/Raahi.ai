import type { CareNeed, Raw } from '@raahi/shared';
import type { ReactNode } from 'react';
import { AGE, NEED, PRIORITY, TYPE } from './care';
import { ReadNote } from './ReadNote';
import type { AiName, NoteReader } from './useNoteReader';

export type Form = Pick<Raw.ReferralIn, 'reason' | 'needs' | 'contact_person'> & {
  priority: Raw.ReferralIn['priority'] | ''; age_group: Raw.ReferralIn['age_group'] | ''; ambulance_type: Raw.ReferralIn['ambulance_type'] | ''; other_need: string; note: string;
};
export const EMPTY: Form = { priority: '', reason: '', needs: [], other_need: '', age_group: '', ambulance_type: '', contact_person: '', note: '' };

/** What is still missing, in words, or nothing. */
export function problem(f: Form): string {
  if (!f.priority) return 'Choose how urgent it is.';
  if (!f.reason.trim()) return 'Write the main problem.';
  if (!f.age_group) return 'Choose the age group.';
  if (f.needs.includes('other') && !f.other_need.trim()) return 'Write what else is needed.';
  if (!f.ambulance_type) return 'Choose the kind of ambulance.';
  if (!f.contact_person.trim()) return 'Write who to call at your hospital, for example “Emergency desk”.';
  return '';
}
export const needsOf = (f: Form) => f.needs.map(n => (n === 'other' ? f.other_need || 'Other' : NEED[n])).join(', ') || 'Nothing special';

interface ChoiceProps { legend: ReactNode; all: Record<string, string>; on(key: string): boolean; onTap(key: string): void; look: 'free' | 'even'; wide?: boolean }
function Choice({ legend, all, on, onTap, look, wide }: ChoiceProps) {
  return (
    <fieldset className={wide ? 'wide2' : undefined}>
      <legend>{legend}</legend>
      <div className={`choice ${look}`}>{Object.entries(all).map(([key, text]) => <button key={key} type="button" className={key} aria-pressed={on(key)} onClick={() => onTap(key)}>{text}</button>)}</div>
    </fieldset>
  );
}

export function PatientForm({ form: f, onChange, reader }: { form: Form; onChange(more: Partial<Form>): void; reader: NoteReader }) {
  const tapNeed = (k: CareNeed) => onChange({ needs: f.needs.includes(k) ? f.needs.filter(n => n !== k) : [...f.needs, k] });
  const by = (name: AiName, text: string) => <span>{text}{reader.marks[name] && <span className="byai">{reader.marks[name]!.check === 'sure' ? 'AI, check' : 'AI, check well'}</span>}</span>;
  return (
    <div className="grid">
      <ReadNote reader={reader} />
      <Choice legend="How urgent?" look="even" all={PRIORITY} on={k => f.priority === k} onTap={k => onChange({ priority: k as Form['priority'] })} />
      <label>{by('reason', 'Main problem')}<input maxLength={200} value={f.reason} onChange={e => onChange({ reason: e.target.value })} /></label>
      <Choice wide legend={by('age_group', 'Age group')} look="free" all={AGE} on={k => f.age_group === k} onTap={k => onChange({ age_group: k as Form['age_group'] })} />
      <Choice wide legend={by('needs', 'What must the hospital have?')} look="free" all={NEED} on={k => f.needs.includes(k as CareNeed)} onTap={k => tapNeed(k as CareNeed)} />
      {f.needs.includes('other') && <label className="wide2">{by('other_need', 'What else is needed?')}<input maxLength={80} value={f.other_need} onChange={e => onChange({ other_need: e.target.value })} /></label>}
      <Choice legend={by('ambulance_type', 'Which ambulance?')} look="even" all={TYPE} on={k => f.ambulance_type === k} onTap={k => onChange({ ambulance_type: k as Form['ambulance_type'] })} />
      <label>{by('contact_person', 'Who can they call at your hospital?')}<input maxLength={80} placeholder="Emergency desk" value={f.contact_person} onChange={e => onChange({ contact_person: e.target.value })} /></label>
      <label className="wide2">{by('note', 'Note for the hospital. Optional')}<input maxLength={500} value={f.note} onChange={e => onChange({ note: e.target.value })} /></label>
    </div>
  );
}
