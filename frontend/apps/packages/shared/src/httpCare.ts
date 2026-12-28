import { ApiError } from './api';
import { Backend, toLine, type CareNeed as RawNeed } from './backend';
import type { CaseOut, Hospital as RawHospital } from './backendTypes';
import { EMPTY_PATIENT, NEED_OPTIONS, type Ambulance, type CareApi, type DriverJob, type DriverStep, type Hospital, type Need, type PatientDetails, type Transfer, type TransferStatus } from './care';
import type { GpsFix } from './types';

/**
 * CareApi on the real server. The server keeps no name, phone, address, ID number or document of a patient, on purpose:
 * a transfer has a patient code and an age group. The code stands where the phone app shows a name.
 */
const AGE: Record<string, string> = { newborn: 'Newborn', child: 'Under 12', teen: '12 to 17', adult: '18 to 59', senior: '60 or older', unknown: 'Age not known' };
const LABEL: Record<string, string> = { icu_bed: 'ICU bed', ventilator: 'Ventilator', oxygen: 'Oxygen', blood: 'Blood', specialist: 'Specialist doctor', cath_lab: 'Heart procedure room', operation_theatre: 'Operating theatre', other: 'Other' };
const NEED: Record<string, RawNeed> = { heart_room: 'cath_lab', icu: 'icu_bed', ventilator: 'ventilator', surgery: 'operation_theatre', blood: 'blood', heart_doctor: 'specialist' };
const hospital = (h: RawHospital): Hospital => ({ id: h.id, name: h.name, area: 'Gurugram', gate: 'Entrance not verified', position: [h.lon, h.lat] });
const noDocuments = () => Promise.reject(new ApiError(501, 'RAAHI does not keep patient documents. Hand them over with the patient.'));

export function transferStatus(c: CaseOut): TransferStatus {
  if (c.status !== 'open') return 'done';
  const s = c.driver_step;
  if (s === 'reached_hospital' || s === 'handover_done') return 'arrived';
  if (s === 'on_the_way') return 'on_way';
  if (s === 'reached_patient' || s === 'patient_on_board') return 'at_pickup';
  return c.hospital_answer.state === 'accepted' || c.hospital_answer.state === 'accepted_with_limits' ? 'accepted' : 'requested';
}
export function toTransfer(c: CaseOut): Transfer {
  const r = c.referral, at = c.position, unknown: RawHospital = { id: '', name: 'Not known', lat: 0, lon: 0 };
  const patient: PatientDetails = { ...EMPTY_PATIENT, name: c.patient_code ?? c.id, age: AGE[r?.age_group ?? 'unknown'], problem: r?.reason ?? '', urgency: c.priority ?? 'urgent' };
  const needs: Need[] = (c.checklist ?? []).map(i => ({ id: i.id, label: i.label.en || LABEL[i.id] || i.id, group: 'room', note: i.who ?? (i.status === 'arranging' ? 'Being arranged' : ''), ready: i.status === 'ready' }));
  return {
    id: c.id, status: transferStatus(c), patient, documents: [], from: hospital(c.sending_hospital ?? unknown), to: c.receiving_hospital ? hospital(c.receiving_hospital) : null, needs, times: { booked: c.created_at ?? undefined, arrives: c.eta?.to === 'receiving_hospital' ? c.eta.arrive_at : undefined, arrived: c.confirmation?.hospital_at ?? undefined },
    ambulance: c.ambulance ? { id: c.ambulance.id, name: c.ambulance.id, type: c.ambulance.type, driver: c.ambulance.driver_name, paramedic: '', plate: '', phone: '', position: at ? [at.lon, at.lat] : [c.sending_hospital?.lon ?? 0, c.sending_hospital?.lat ?? 0], minutesAway: Math.round(c.eta?.minutes ?? 0) } : null,
    position: at ? [at.lon, at.lat] : null, geometry: [], kmLeft: (c.eta?.distance_m ?? 0) / 1000, minutesLeft: Math.round(c.eta?.minutes ?? 0), greenPath: false,
  };
}

export class HttpCareApi implements CareApi {
  readonly server: Backend;
  private drafts = new Map<string, Transfer>();
  constructor(server: Backend | string) { this.server = typeof server === 'string' ? new Backend(server) : server; }
  setToken(t: string | null) { this.server.setToken(t); }

  async me() { const m = await this.server.me(); if (!m.hospital) throw new ApiError(403, 'This account does not belong to a hospital.'); return { hospital: hospital(m.hospital), staffName: m.username }; }
  async listHospitals() { return (await this.server.shortlist([])).hospitals.map(hospital); }
  async listTransfers() {
    const [m, cases] = await Promise.all([this.server.me(), this.server.cases()]), all = await Promise.all(cases.map(async c => { const t = toTransfer(c); if (c.status === 'open' && c.ambulance) { const r = await this.server.caseRoute(c.id); t.geometry = toLine(r.coords); if (r.traffic) t.traffic = r.traffic; } return t; }));
    return m.role === 'receiving_hospital' ? { incoming: all.filter(t => t.status !== 'done'), outgoing: [] } : { incoming: [], outgoing: [...this.drafts.values(), ...all] };
  }
  findPatient() { return Promise.resolve(null); }
  /** Kept in this app only, until it is sent. */
  async savePatient(p: PatientDetails, id = `draft-${Date.now()}`) { const t: Transfer = { id, status: 'draft', patient: { ...EMPTY_PATIENT, name: p.name, age: p.age, problem: p.problem, urgency: p.urgency }, documents: [], from: (await this.me()).hospital, to: null, needs: [], ambulance: null, times: {}, position: null, geometry: [], kmLeft: 0, minutesLeft: 0, greenPath: false }; this.drafts.set(id, t); return t; }
  addDocument() { return noDocuments(); }
  removeDocument() { return noDocuments(); }
  askForDocument() { return noDocuments(); }
  /** The ambulance service chooses the ambulance, so a hospital sees none to choose from. */
  listAmbulances(): Promise<Ambulance[]> { return Promise.resolve([]); }
  async book(id: string, c: { toHospitalId: string; ambulanceId: string; needIds: string[] }) {
    const d = this.drafts.get(id); if (!d) throw new ApiError(404, 'Enter the patient again.');
    const years = Number(d.patient.age), needs = c.needIds.map(n => NEED[n]).filter(Boolean), extra = c.needIds.filter(n => !NEED[n]).map(n => NEED_OPTIONS.find(o => o.id === n)?.label ?? n);
    const made = await this.server.createCase({ priority: d.patient.urgency, reason: d.patient.problem, needs: [...needs, ...(extra.length ? ['other' as const] : [])], other_need: extra.length ? extra.join(', ') : null, age_group: !Number.isFinite(years) ? 'unknown' : years < 12 ? 'child' : years < 18 ? 'teen' : years < 60 ? 'adult' : 'senior', ambulance_type: d.patient.urgency === 'critical' ? 'advanced' : 'basic', receiving_hospital: c.toHospitalId, contact_person: 'Emergency desk', staff_confirmed: true, request_id: id });
    this.drafts.delete(id); return toTransfer(made);
  }
  async setReady(id: string, need: string, ready: boolean) { return toTransfer(await this.server.checklist(id, need, ready ? 'ready' : 'not_started')); }

  private async job(c: CaseOut): Promise<DriverJob> {
    const t = toTransfer(c), minutes = Math.round(c.eta?.minutes ?? 0), accepted = c.driver_step !== null && c.driver_step !== undefined;
    return { id: c.id, status: t.status === 'accepted' && !accepted ? 'requested' : t.status === 'requested' && accepted ? 'accepted' : t.status, urgency: t.patient.urgency, from: t.from, to: t.to!, ambulance: t.ambulance!, times: t.times, needsReady: t.needs.filter(n => n.ready).length, needsTotal: t.needs.length, greenPath: false, greenMinutes: minutes, normalMinutes: minutes, signals: [], waiting: c.next_action === 'wait_for_hospital' ? 'The hospital declined. Another one is being chosen.' : '' };
  }
  async currentJob() { const c = (await this.server.cases('open')).find(x => x.ambulance); return c ? this.job(c) : null; }
  /** One tap in the phone app can be two steps on the server. Each is taken only if it is the next one. */
  async updateJob(id: string, step: DriverStep) {
    const steps = { accept: ['accepted', 'started'], at_pickup: ['reached_patient'], left_pickup: ['patient_on_board', 'on_the_way'], arrived: ['reached_hospital'], done: ['handover_done'] } as const;
    let c = await this.server.case(id); const list = steps[step] as readonly string[];
    for (const s of list.slice(Math.max(0, list.indexOf(c.next_step ?? '')))) c = await this.server.step(id, s as never);
    return this.job(c);
  }
  async sendJobLocation(id: string, f: GpsFix) { await this.server.sendPosition(id, { lat: f.position[1], lon: f.position[0], age_s: Math.max(0, Math.round((Date.now() - Date.parse(f.timestamp)) / 1000)) }); }
}
