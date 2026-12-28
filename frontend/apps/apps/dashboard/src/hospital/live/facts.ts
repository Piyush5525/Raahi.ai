import type { Case } from '../care';

/** The ambulance stands at the hospital. */
export const arrived = (c: Case) => c.driver_step === 'reached_hospital' || c.driver_step === 'handover_done' || c.status !== 'open';
export const minutesOf = (c: Case) => (c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} min` : null);
/** When it reaches the receiving hospital. Before the patient is on board nobody has worked that out. */
export const arrivesAt = (c: Case) => (!arrived(c) && c.eta?.to === 'receiving_hospital' ? c.eta.arrive_at : null);

const STEPS = ['accepted', 'started', 'reached_patient', 'patient_on_board', 'on_the_way', 'reached_hospital', 'handover_done'];
/** How many of the driver's steps are done. */
export const stepsDone = (c: Case) => ({ done: c.driver_step ? STEPS.indexOf(c.driver_step) + 1 : 0, of: STEPS.length });

/** What this person should do now, in words. */
export const DUE: Record<string, string> = {
  answer_referral: 'Answer this request', assign_ambulance: 'Choose an ambulance', answer_help: 'The driver asks for help', free_ambulance: 'Free the ambulance', choose_another_hospital: 'Choose another hospital',
  confirm_received: 'Confirm that the patient is here', get_ready: 'Get ready', check_not_arrived: 'The hospital says the patient is not there',
};
