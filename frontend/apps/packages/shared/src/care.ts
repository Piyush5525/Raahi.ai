import type { GpsFix, LngLat } from './types';

/** Hospitals and clinics move patients between each other. Only their staff enter patient details. */
export interface Hospital { id: string; name: string; area: string; gate: string; position: LngLat }
export type Urgency = 'critical' | 'urgent' | 'stable';
export const URGENCY_LABEL: Record<Urgency, string> = { critical: 'Critical', urgent: 'Urgent', stable: 'Stable' };

export interface PatientDetails {
  hospitalId: string; name: string; age: string; bloodGroup: string; problem: string; allergies: string;
  oxygen: string; pulse: string; bloodPressure: string; conditions: string; treatmentGiven: string; familyContact: string; urgency: Urgency;
}
export const EMPTY_PATIENT: PatientDetails = { hospitalId: '', name: '', age: '', bloodGroup: '', problem: '', allergies: '', oxygen: '', pulse: '', bloodPressure: '', conditions: '', treatmentGiven: '', familyContact: '', urgency: 'urgent' };

export type DocumentKind = 'ecg' | 'id_card' | 'insurance' | 'prescriptions' | 'consent' | 'other';
export const DOCUMENT_LABEL: Record<DocumentKind, string> = { ecg: 'ECG recording', id_card: 'ID card', insurance: 'Health insurance card', prescriptions: 'Past prescriptions', consent: 'Consent form', other: 'Other document' };
export interface CaseDocument { id: string; kind: DocumentKind; fileName: string; addedAt: string; addedBy: string; url?: string }
/** `file` is a File in the browser, or { uri, name, type } on a phone. */
export interface Upload { kind: DocumentKind; fileName: string; file: unknown }

export type NeedGroup = 'room' | 'people' | 'family';
export const GROUP_LABEL: Record<NeedGroup, string> = { room: 'Room and equipment', people: 'Blood and people', family: 'For the family' };
export interface NeedOption { id: string; label: string; group: NeedGroup }
export const NEED_OPTIONS: NeedOption[] = [
  { id: 'heart_room', label: 'Heart procedure room', group: 'room' }, { id: 'icu', label: 'ICU bed', group: 'room' }, { id: 'ventilator', label: 'Ventilator', group: 'room' }, { id: 'stretcher', label: 'Stretcher and ECG machine', group: 'room' }, { id: 'surgery', label: 'Operating theatre', group: 'room' },
  { id: 'blood', label: 'Matched blood', group: 'people' }, { id: 'heart_doctor', label: 'Heart doctor', group: 'people' }, { id: 'nurses', label: 'Emergency nurses', group: 'people' },
  { id: 'waiting_room', label: 'Family waiting room', group: 'family' }, { id: 'wheelchair', label: 'Wheelchair', group: 'family' }, { id: 'interpreter', label: 'Interpreter', group: 'family' }];
export interface Need extends NeedOption { note: string; ready: boolean }

export interface Ambulance { id: string; name: string; type: 'basic' | 'advanced'; driver: string; paramedic: string; plate: string; phone: string; position: LngLat; minutesAway: number }
export const AMBULANCE_LABEL = { basic: 'Basic life support', advanced: 'Advanced life support' } as const;

export type TransferStatus = 'draft' | 'requested' | 'accepted' | 'at_pickup' | 'on_way' | 'arrived' | 'done';
export const TRANSFER_LABEL: Record<TransferStatus, string> = { draft: 'Draft', requested: 'Asked', accepted: 'To pickup', at_pickup: 'At pickup', on_way: 'On the way', arrived: 'Arrived', done: 'Finished' };
export interface TransferTimes { booked?: string; reachedPickup?: string; leftPickup?: string; arrives?: string; arrived?: string; leaves?: string }

/** How the traffic moves along `geometry`, in kilometres from its start. `unknown`: no live speed, so never show it as clear. */
export interface TransferTraffic { parts: { fromKm: number; toKm: number; level: 'clear' | 'slow' | 'heavy' | 'unknown' }[]; simulated: boolean; /** Seconds since the oldest live speed that was used. */ ageS: number | null }
export interface Transfer {
  id: string; status: TransferStatus; patient: PatientDetails; documents: CaseDocument[];
  from: Hospital; to: Hospital | null; needs: Need[]; ambulance: Ambulance | null; times: TransferTimes;
  position: LngLat | null; geometry: LngLat[]; kmLeft: number; minutesLeft: number; greenPath: boolean; traffic?: TransferTraffic;
}

export interface SignalAhead { junction: string; position: LngLat; state: 'green' | 'asked' | 'unknown' }
/** What the driver gets. It has no name, readings or documents: only the trip and how urgent it is. */
export interface DriverJob {
  id: string; status: TransferStatus; urgency: Urgency; from: Hospital; to: Hospital; ambulance: Ambulance; times: TransferTimes;
  needsReady: number; needsTotal: number; greenPath: boolean; greenMinutes: number; normalMinutes: number; signals: SignalAhead[]; waiting: string;
}
export type DriverStep = 'accept' | 'at_pickup' | 'left_pickup' | 'arrived' | 'done';

export interface CareApi {
  setToken(token: string | null): void;
  /* hospital staff */
  me(): Promise<{ hospital: Hospital; staffName: string }>;
  listHospitals(): Promise<Hospital[]>;
  listTransfers(): Promise<{ incoming: Transfer[]; outgoing: Transfer[] }>;
  findPatient(hospitalId: string): Promise<PatientDetails | null>;
  savePatient(details: PatientDetails, transferId?: string): Promise<Transfer>;
  addDocument(transferId: string, upload: Upload): Promise<Transfer>;
  removeDocument(transferId: string, documentId: string): Promise<Transfer>;
  askForDocument(transferId: string): Promise<void>;
  listAmbulances(): Promise<Ambulance[]>;
  book(transferId: string, choice: { toHospitalId: string; ambulanceId: string; needIds: string[] }): Promise<Transfer>;
  setReady(transferId: string, needId: string, ready: boolean): Promise<Transfer>;
  /* ambulance driver */
  currentJob(): Promise<DriverJob | null>;
  updateJob(id: string, step: DriverStep, greenPath?: boolean): Promise<DriverJob>;
  sendJobLocation(id: string, fix: GpsFix): Promise<void>;
}

export const hasConsent = (t: Pick<Transfer, 'documents'>) => t.documents.some(d => d.kind === 'consent');
export const isBooked = (t: Transfer) => t.status !== 'draft';
/** The first thing wrong with a patient form, or an empty string. */
export function patientError(p: PatientDetails): string {
  const age = Number(p.age);
  if (!p.name.trim()) return 'Enter the patient’s name.';
  if (!p.age.trim() || !Number.isFinite(age) || age < 0 || age > 120) return 'Enter an age from 0 to 120.';
  if (!p.problem.trim()) return 'Enter the main problem.';
  if (!p.allergies.trim()) return 'Enter allergies. Write "None known" if there are none.';
  if (p.oxygen && !(Number(p.oxygen) > 0 && Number(p.oxygen) <= 100)) return 'Oxygen must be from 1 to 100.';
  if (p.bloodPressure && !/^\d{2,3}\/\d{2,3}$/.test(p.bloodPressure.trim())) return 'Write blood pressure like 120/80.';
  return '';
}
