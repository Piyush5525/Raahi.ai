import { errorText, type Raw } from '@raahi/shared';
import { useCallback, useEffect, useRef, useState } from 'react';
import { server } from './config';

export type Case = Raw.CaseOut;
/** The transfers of this person: fresh by live events, and asked for every 15 s in case one was missed. `cases` is null until the server answered. */
export function useCases(say: (text: string) => void) {
  const [cases, setCases] = useState<Case[] | null>(null), [error, setError] = useState(''), [live, setLive] = useState(false), wait = useRef<ReturnType<typeof setTimeout>>(undefined), tell = useRef(say);
  tell.current = say;
  const again = useCallback(async () => { try { setCases(await server.cases()); setError(''); } catch (e) { setError(errorText(e)); } }, []);
  useEffect(() => {
    void again(); const every = setInterval(() => void again(), 15000);
    const stop = server.live(m => {
      if (m.type === 'ping' || m.type === 'hello' || m.type === 'presence') return;
      if (m.type === 'position') return setCases(l => l && l.map(c => (c.id === m.case_id ? { ...c, position: m.position, eta: m.eta ?? c.eta } : c)));
      if ('text' in m && !m.missed) tell.current(m.text.en);
      clearTimeout(wait.current); wait.current = setTimeout(() => void again(), 250);
    }, up => { setLive(up); if (up) void again(); });
    return () => { clearInterval(every); clearTimeout(wait.current); stop(); };
  }, [again]);
  const replace = useCallback((c: Case) => setCases(l => (l?.some(x => x.id === c.id) ? l.map(x => (x.id === c.id ? { ...x, ...c } : x)) : [c, ...(l ?? [])])), []);
  return { cases, error, live, again, replace };
}
/** "12 s ago", from a number of seconds. */
export const ago = (s: number) => (s < 60 ? `${Math.max(0, Math.round(s))} s ago` : s < 3600 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`);
