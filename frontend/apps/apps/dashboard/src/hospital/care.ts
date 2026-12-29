import { toLine, type LngLat, type MapGate, type Raw, type TurnStep, type TransferTraffic } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { server } from '../config';
import { usePoll } from '../components/ui';
import { useLive } from '../live';

export type Case = Raw.CaseOut;
export { AGE, HELP, KIT, NEED, PRIORITY, running, stage, STEP, TYPE } from '@raahi/shared';

/** The transfers this person follows, kept fresh by live events, and by asking every 15 s in case an event was missed. */
export function useCases() {
  const wait = useRef<ReturnType<typeof setTimeout>>(undefined), was = useRef(false);
  const poll = usePoll(() => server.cases(), 15000, []), { again, setData } = poll;
  const soon = useCallback(() => { clearTimeout(wait.current); wait.current = setTimeout(() => void again(), 250); }, [again]);
  const live = useLive(m => {
    if (m.type === 'position' && m.case_id) setData(l => l && l.map(c => (c.id === m.case_id ? { ...c, position: m.position, eta: m.eta ?? c.eta } : c)));
    else if ('text' in m) soon();
  });
  useEffect(() => { if (live && !was.current) soon(); was.current = live; }, [live, soon]);
  useEffect(() => () => clearTimeout(wait.current), []);
  const replace = useCallback((c: Case) => { setData(l => (l ? (l.some(x => x.id === c.id) ? l.map(x => (x.id === c.id ? { ...x, ...c } : x)) : [c, ...l]) : [c])); void again(); }, [again, setData]);
  // when the list last came from the server
  const [at, setAt] = useState(0);
  useEffect(() => { if (poll.data) setAt(Date.now()); }, [poll.data]);
  return { cases: poll.data, error: poll.error, live, at, replace, again };
}
/** The way behind an estimate, and what is known of its traffic. */
export interface Way { line: LngLat[]; traffic: TransferTraffic | null; steps: TurnStep[]; /** Gates on it that may be locked. */ gates: MapGate[]; wrongWay: boolean; minutes: number | null }
/** The ways of the running transfers, asked for again every 10 s and when a step changes. */
export function useWays(cases: Case[]) {
  const [ways, setWays] = useState<Record<string, Way>>({});
  const ids = useMemo(() => cases.filter(c => c.status === 'open' && c.ambulance && c.driver_step !== 'reached_hospital').map(c => `${c.id}|${c.driver_step ?? ''}|${c.receiving_hospital?.id ?? ''}`).slice(0, 12).join(), [cases]);
  useEffect(() => {
    let over = false;
    const list = ids ? ids.split(',').map(x => x.split('|')[0]) : [];
    const ask = async () => {
      const got = await Promise.all(list.map(async id => { const r = await server.caseRoute(id).catch(() => null); return [id, { line: toLine(r?.coords ?? []), traffic: r?.traffic ?? null, steps: r?.steps ?? [], gates: r?.gates ?? [], wrongWay: !!r?.wrong_way, minutes: r?.estimate?.minutes ?? null }] as const; }));
      if (!over) setWays(Object.fromEntries(got));
    };
    void ask();
    const t = setInterval(() => { if (list.length && !document.hidden) void ask(); }, 10000);
    return () => { over = true; clearInterval(t); };
  }, [ids]);
  return ways;
}
