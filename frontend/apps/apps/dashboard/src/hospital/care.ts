import { toLine, type LatLon, type LngLat, type Raw } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { server } from '../config';
import { useToast, usePoll } from '../components/ui';

export type Case = Raw.CaseOut;
export { AGE, HELP, KIT, NEED, PRIORITY, running, stage, STEP, TYPE } from '@raahi/shared';

/** The transfers this person follows, kept fresh by live events, and by asking every 15 s in case an event was missed. */
export function useCases() {
  const toast = useToast(), [live, setLive] = useState(false), wait = useRef<ReturnType<typeof setTimeout>>(undefined), say = useRef(toast);
  say.current = toast;
  const poll = usePoll(() => server.cases(), 15000, []), { again, setData } = poll;
  useEffect(() => {
    const soon = () => { clearTimeout(wait.current); wait.current = setTimeout(() => void again(), 250); };
    const stop = server.live(m => {
      if (m.type === 'ping' || m.type === 'hello') return;
      if (m.type === 'position') { if (m.case_id) setData(l => l && l.map(c => (c.id === m.case_id ? { ...c, position: m.position, eta: m.eta ?? c.eta } : c))); return; }
      if (!('text' in m)) return;
      if (!m.missed) say.current(m.text.en);
      soon();
    }, up => setLive(was => { if (up && !was) soon(); return up; }));
    return () => { clearTimeout(wait.current); stop(); };
  }, [again, setData]);
  const replace = useCallback((c: Case) => { setData(l => (l ? (l.some(x => x.id === c.id) ? l.map(x => (x.id === c.id ? { ...x, ...c } : x)) : [c, ...l]) : [c])); void again(); }, [again, setData]);
  return { cases: poll.data, error: poll.error, live, replace, again };
}
/** The line behind each running estimate, asked for again every 10 s and when a step changes. */
export function useLines(cases: Case[]) {
  const [lines, setLines] = useState<Record<string, LatLon[]>>({}), ids = useMemo(() => cases.filter(c => c.status === 'open' && c.ambulance && c.driver_step !== 'reached_hospital').map(c => `${c.id}|${c.driver_step ?? ''}|${c.receiving_hospital?.id ?? ''}`).slice(0, 12).join(), [cases]);
  useEffect(() => {
    let over = false; const list = ids ? ids.split(',').map(x => x.split('|')[0]) : [];
    const ask = async () => { const got = await Promise.all(list.map(async id => [id, (await server.caseRoute(id).catch(() => null))?.coords ?? []] as const)); if (!over) setLines(Object.fromEntries(got)); };
    void ask(); const t = setInterval(() => { if (list.length && !document.hidden) void ask(); }, 10000);
    return () => { over = true; clearInterval(t); };
  }, [ids]);
  return useMemo(() => Object.fromEntries(Object.entries(lines).map(([k, v]) => [k, toLine(v)])) as Record<string, LngLat[]>, [lines]);
}
