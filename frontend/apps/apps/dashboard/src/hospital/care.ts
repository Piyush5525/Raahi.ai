import { toLine, type CaseStatus, type LatLon, type LngLat, type Raw, type StepName } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { server } from '../config';
import { useToast, usePoll } from '../components/ui';

export type Case = Raw.CaseOut;
export const PRIORITY = { critical: 'Critical', urgent: 'Urgent', stable: 'Stable' } as const;
export const NEED: Record<string, string> = { icu_bed: 'ICU bed', ventilator: 'Ventilator', oxygen: 'Oxygen', blood: 'Blood', specialist: 'Specialist doctor', cath_lab: 'Heart procedure room', operation_theatre: 'Operating theatre', other: 'Other' };
export const AGE: Record<string, string> = { newborn: 'Newborn (under 28 days)', child: 'Under 12', teen: '12 to 17', adult: '18 to 59', senior: '60 or older', unknown: 'Not known' };
export const KIT: Record<string, string> = { stretcher: 'Stretcher', oxygen: 'Oxygen', ventilator: 'Ventilator', monitor: 'Heart monitor', blood_box: 'Cold box for blood' };
export const TYPE = { basic: 'Basic life support', advanced: 'Advanced life support' } as const;
export const HELP: Record<string, string> = { breakdown: 'Vehicle breakdown', medical: 'Medical help', blocked: 'Road blocked', other: 'Help needed' };
export const STEP: Record<StepName, { todo: string; done: string }> = {
  accepted: { todo: 'Accept the job', done: 'Accepted' }, started: { todo: 'Start driving', done: 'On the way to the pickup' }, reached_patient: { todo: 'I am at the pickup', done: 'At the pickup' }, patient_on_board: { todo: 'Patient is on board', done: 'Patient on board' },
  on_the_way: { todo: 'Leave for the hospital', done: 'On the way to the hospital' }, reached_hospital: { todo: 'I am at the hospital', done: 'At the hospital' }, handover_done: { todo: 'Patient handed over', done: 'Handed over' },
};
const OVER: Record<Exclude<CaseStatus, 'open'>, [string, string]> = { waiting_for_confirmation: ['Confirm arrival', 'accepted'], closed: ['Finished', 'done'], closed_unconfirmed: ['Finished, not confirmed', 'accepted'], cancelled: ['Cancelled', 'done'] };
/** [words, colour class] of where a transfer stands. */
export function stage(c: Case): [string, string] {
  if (c.status !== 'open') return OVER[c.status];
  if (c.hospital_answer.state === 'declined') return ['Declined', 'critical'];
  if (c.driver_step) return [STEP[c.driver_step].done, c.driver_step === 'on_the_way' || c.driver_step === 'reached_hospital' ? 'on_way' : 'accepted'];
  if (c.hospital_answer.state === 'waiting') return ['Waiting for the hospital', 'requested'];
  return [c.ambulance ? 'Ambulance chosen' : 'Accepted, no ambulance yet', 'accepted'];
}
export const running = (c: Case) => c.status === 'open' || c.status === 'waiting_for_confirmation';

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
