import { errorText, type CareNeed, type Raw } from '@raahi/shared';
import { useCallback, useEffect, useRef, useState } from 'react';
import { server } from '../config';
import type { Form } from './SendForm';

export type AiName = NonNullable<Raw.ReadingIn['typed']>[number];
const NAMES: AiName[] = ['reason', 'needs', 'other_need', 'ambulance_type', 'age_group', 'contact_person', 'note'];
const GIVE_UP_MS = 45000;

/**
 * Fills the form from a note. The reader never sets how urgent it is and never chooses the hospital. It never changes a field that a person has touched:
 * what it found for those is offered beside them.
 */
export function useNoteReader(fill: (more: Partial<Form>) => void) {
  const [status, setStatus] = useState<Raw.AiStatus['state'] | null>(null), [message, setMessage] = useState(''), [reading, setReading] = useState(false), [seconds, setSeconds] = useState(0);
  const [marks, setMarks] = useState<Partial<Record<AiName, Raw.AiField>>>({}), [offers, setOffers] = useState<Partial<Record<AiName, Raw.AiField>>>({});
  const touched = useRef(new Set<AiName>()), run = useRef(0), latest = useRef(fill);
  latest.current = fill;
  useEffect(() => { server.aiStatus().then(s => { setStatus(s.state); setMessage(s.message ?? ''); }).catch(() => setStatus('off')); return () => { run.current++; }; }, []);

  const put = (name: AiName, f: Raw.AiField) => latest.current({ [name]: name === 'needs' ? (Array.isArray(f.value) ? f.value as CareNeed[] : []) : String(f.value) });
  const take = useCallback((r: Raw.NoteReading) => {
    const found: Partial<Record<AiName, Raw.AiField>> = {};
    for (const n of NAMES) { const f = r.fields?.[n]; if (f?.known && !touched.current.has(n)) { put(n, f); found[n] = f; } }
    setMarks(m => ({ ...m, ...found }));
    setOffers(Object.fromEntries(Object.entries(r.not_filled).filter(([, f]) => f.known)));
  }, []);
  const read = async (text: string) => {
    const mine = ++run.current, began = Date.now(), typed = () => [...touched.current];
    setReading(true); setSeconds(0); setOffers({}); setMessage('');
    const wait = (r: Raw.NoteReading): void => {
      if (mine !== run.current) return;
      setMessage(r.message); setSeconds(Math.round(r.seconds));
      if (r.ai === 'loading') setStatus('loading');
      if (r.ai !== 'reading' || !r.id) { setReading(false); if (r.ai === 'ready') { setStatus('ready'); take(r); } return; }
      if (Date.now() - began > GIVE_UP_MS) { setReading(false); setMessage('The reader took too long. Fill in the form by hand.'); return; }
      setTimeout(() => { if (mine === run.current) server.noteReading(r.id!, typed()).then(wait).catch(stop); }, 1000);
    };
    const stop = (e: unknown) => { if (mine === run.current) { setReading(false); setMessage(errorText(e)); } };
    try { wait(await server.readNote(text, typed())); } catch (e) { stop(e); }
  };
  return {
    status, message, reading, seconds, marks, offers, read,
    /** A person has changed these fields: they belong to the person now. */
    touch: (more: Partial<Form>) => {
      const names = NAMES.filter(n => n in more);
      if (!names.length) return;
      names.forEach(n => touched.current.add(n));
      setMarks(m => { const left = { ...m }; names.forEach(n => delete left[n]); return left; });
    },
    /** Takes what the reader found for a field that a person had filled in. */
    use: (name: AiName) => {
      const f = offers[name];
      if (!f) return;
      put(name, f);
      setMarks(m => ({ ...m, [name]: f }));
      setOffers(o => { const left = { ...o }; delete left[name]; return left; });
    },
    filled: Object.keys(marks) as AiName[],
  };
}
export type NoteReader = ReturnType<typeof useNoteReader>;
