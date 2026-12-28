import type { CaseStatus, StepName } from './backend';
import type * as Raw from './backendTypes';

/** The words for a transfer, the same on the web and on the phone. */
type Case = Raw.CaseOut;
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
