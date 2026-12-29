import { useState } from 'react';
import { Icon } from '../components/icons';
import { AGE, NEED, TYPE } from './care';
import type { AiName, NoteReader } from './useNoteReader';

const NAME: Record<AiName, string> = { reason: 'Main problem', needs: 'What the hospital must have', other_need: 'What else is needed', ambulance_type: 'Ambulance', age_group: 'Age group', contact_person: 'Contact', note: 'Note' };
const WHY: Record<string, string> = { medical: 'medical', not_in_note: 'not plainly in the note', unclear: 'the note is unclear', orders_in_note: 'the note gives orders', not_found: 'not found' };
const say = (v: string | string[]) => (Array.isArray(v) ? v.map(n => NEED[n] ?? n).join(', ') : AGE[v] ?? (TYPE as Record<string, string>)[v] ?? v);

/** An existing note in, a filled form out. Staff check every field before it is sent. */
export function ReadNote({ reader: r }: { reader: NoteReader }) {
  const [text, setText] = useState(''), off = r.status === 'off', unsure = r.filled.filter(n => r.marks[n]?.check === 'please_check'), offers = Object.keys(r.offers) as AiName[];
  return (
    <details className="readnote sub">
      <summary><Icon name="log" /><span><b>Fill this in from a note</b><small>The AI reads it. You check every field.</small></span></summary>
      <label>The note<textarea maxLength={500} value={text} placeholder="For example: 58 M, chest pain, needs ICU and oxygen, call emergency desk" onChange={e => setText(e.target.value)} /></label>
      <p className="quiet">No name, phone number, address or ID number. The AI never chooses how urgent it is or which hospital.</p>
      {(r.message || off) && <p className={off ? 'note' : 'quiet'} role="status">{r.message || 'The reader is off. Fill in the form by hand.'}</p>}
      {r.reading && <div className="working" role="status"><i />Reading, {r.seconds} s. You can fill in the form meanwhile.</div>}
      {unsure.length > 0 && !r.reading && <p className="note">Look at these most carefully: {unsure.map(n => `${NAME[n].toLowerCase()}${r.marks[n]?.why ? ` (${WHY[r.marks[n]!.why!] ?? r.marks[n]!.why})` : ''}`).join(', ')}.</p>}
      {offers.map(n => <p key={n} className="offerrow"><span><b>{NAME[n]}</b>: the note says “{say(r.offers[n]!.value)}”. Yours was kept.</span><button type="button" className="plain" onClick={() => r.use(n)}>Use the note</button></p>)}
      <button type="button" className="main" disabled={off || r.reading || !text.trim()} onClick={() => void r.read(text.trim())}>{r.reading ? 'Reading' : 'Read the note'}</button>
    </details>
  );
}
