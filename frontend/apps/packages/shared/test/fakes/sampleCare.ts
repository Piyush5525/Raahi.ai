/** Test-only stand-in for the care backend. The apps always use HttpCareApi. */
import { ApiError, ConflictError } from '../../src/api';
import { EMPTY_PATIENT, hasConsent, NEED_OPTIONS, patientError, type Ambulance, type CareApi, type CaseDocument, type DocumentKind, type DriverJob, type DriverStep, type Hospital, type Need, type PatientDetails, type Transfer, type Upload } from '../../src/care';
import { lineLength, locateOnLine, pointAt } from '../../src/geo';
import { junction } from '../../src/gurugram';
import { arcMinutes, pathLine, roadLine, tripPath } from '../../src/roads';
import type { GpsFix, LngLat } from '../../src/types';

const at = (min: number) => new Date(Date.now() + min * 60000).toISOString(), clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T, wait = (ms: number) => new Promise(r => setTimeout(r, ms));
const hospital = (id: string, name: string, area: string, gate: string, j: string): Hospital => ({ id, name, area, gate, position: junction(j).position });
/* Invented hospitals, placed at real junctions. */
const HOSPITALS = [hospital('H-CITY', 'City Hospital', 'Millennium City Centre', 'Gate 2', 'MCC'), hospital('H-SUN', 'Sunrise Clinic', 'Rajiv Chowk', 'Main door', 'RAJ'), hospital('H-LAKE', 'Lakeview Hospital', 'Sector 56', 'Emergency gate', 'S56'), hospital('H-PALM', 'Palm Heart Centre', 'Cyber Hub', 'Gate 1', 'CYB')];
const H = (id: string) => HOSPITALS.find(h => h.id === id)!;
const car = (id: string, type: Ambulance['type'], driver: string, paramedic: string, j: string, minutesAway: number): Ambulance => ({ id, name: `Ambulance ${id}`, type, driver, paramedic, plate: 'Not added', phone: '', position: junction(j).position, minutesAway });
const CARS = [car('A-15', 'basic', 'Deepak Yadav', 'Neha Gill', 'GAL', 5), car('A-12', 'advanced', 'Ravi Kumar', 'Anita Rao', 'CYB', 7), car('A-03', 'advanced', 'Salim Sheikh', 'George Mathew', 'SUB', 11), car('A-07', 'basic', 'Mohan Lal', 'Pooja Nair', 'OLD', 14)];
/** Along the real roads. */
const line = (...ids: string[]) => roadLine(...ids.map(i => junction(i).position));
const doc = (kind: DocumentKind, fileName: string, addedBy: string, min: number): CaseDocument => ({ id: `d-${kind}`, kind, fileName, addedBy, addedAt: at(min) });
const need = (id: string, note: string, ready: boolean): Need => ({ ...NEED_OPTIONS.find(n => n.id === id)!, note, ready });
const person = (p: Partial<PatientDetails>): PatientDetails => ({ ...EMPTY_PATIENT, ...p });
const RECORDS: PatientDetails[] = [
  person({ hospitalId: 'CH-20418', name: 'Farah Siddiqui', age: '63', bloodGroup: 'O positive', problem: 'Needs heart surgery', allergies: 'Penicillin', oxygen: '94', pulse: '104', bloodPressure: '148/92', conditions: 'Diabetes', treatmentGiven: 'Oxygen', familyContact: 'Sameer Siddiqui, son', urgency: 'critical' }),
  person({ hospitalId: 'CH-20377', name: 'Dev Malik', age: '7', bloodGroup: 'A positive', problem: 'Broken arm, needs surgery', allergies: 'None known', oxygen: '99', pulse: '96', bloodPressure: '102/64', treatmentGiven: 'Splint', familyContact: 'Ritu Malik, mother', urgency: 'stable' })];

const blank = { needs: [] as Need[], ambulance: null, times: {}, position: null, geometry: [] as LngLat[], kmLeft: 0, minutesLeft: 0, greenPath: false, to: null };
function start(): Transfer[] {
  const meera = line('RAJ', 'MCC'), here = pointAt(meera, 1.9);
  return [
    { id: 'T-101', status: 'on_way', from: H('H-SUN'), to: H('H-CITY'), ambulance: CARS[1], greenPath: true, geometry: meera, position: here, kmLeft: 0, minutesLeft: 8, times: { booked: at(-17), reachedPickup: at(-10), leftPickup: at(-4), arrives: at(8), leaves: at(27) },
      patient: person({ hospitalId: 'SC-20418', name: 'Meera Joshi', age: '58', bloodGroup: 'B positive', problem: 'Chest pain, awake', allergies: 'Penicillin', oxygen: '93', pulse: '112', bloodPressure: '150/95', conditions: 'High blood pressure, diabetes', treatmentGiven: 'Oxygen, aspirin 300 mg', familyContact: 'Arjun Joshi, son', urgency: 'critical' }),
      documents: [doc('ecg', 'ecg.pdf', 'Sunrise Clinic', -28), doc('id_card', 'id-card.jpg', 'Sunrise Clinic', -26), doc('insurance', 'insurance.jpg', 'Sunrise Clinic', -26), doc('prescriptions', 'prescriptions.pdf', 'Sunrise Clinic', -24), doc('consent', 'consent.pdf', 'Sunrise Clinic', -22)],
      needs: [need('heart_room', 'Room 2, on standby', true), need('icu', 'Bed 4 being cleaned', false), need('ventilator', 'At bed 4', true), need('stretcher', 'Gate 2', true), need('blood', 'Blood bank is matching it', false), need('heart_doctor', 'Dr. Sana Kapoor', true), need('nurses', '2 at Gate 2', true), need('waiting_room', 'Her son is coming', false)] },
    { id: 'T-102', status: 'at_pickup', from: H('H-LAKE'), to: H('H-CITY'), ambulance: CARS[3], greenPath: false, geometry: line('S56', 'MCC'), position: junction('S56').position, kmLeft: 0, minutesLeft: 26, times: { booked: at(-20), reachedPickup: at(-2), arrives: at(26), leaves: at(45) },
      patient: person({ hospitalId: 'LV-311', name: 'Imran Khan', age: '34', bloodGroup: 'AB positive', problem: 'Fractured wrist', allergies: 'None known', oxygen: '98', pulse: '84', bloodPressure: '124/80', familyContact: 'Sara Khan, wife', urgency: 'stable' }), documents: [doc('id_card', 'id-card.jpg', 'Lakeview Hospital', -30), doc('consent', 'consent.pdf', 'Lakeview Hospital', -29)], needs: [need('wheelchair', '', false), need('nurses', '', false)] },
    { ...blank, id: 'T-103', status: 'draft', from: H('H-CITY'), patient: person({ hospitalId: 'CH-20390', name: 'Kavita Rao', age: '41', bloodGroup: 'O negative', problem: 'Kidney specialist needed', allergies: 'None known', urgency: 'urgent' }), documents: [doc('id_card', 'id-card.jpg', 'City Hospital', -50)] },
  ];
}

/** A small in-memory hospital backend. Used until the real one is ready. */
export class SampleCareApi implements CareApi {
  private all = start(); private n = 104; private began = Date.now();
  constructor(private delayMs = 200) { for (const t of this.all) if (t.geometry.length) t.kmLeft = this.left(t); }
  setToken() {}
  private left(t: Transfer) { return t.position ? Math.max(0, lineLength(t.geometry) - locateOnLine(t.geometry, t.position).km) : 0; }
  private find(id: string) { const t = this.all.find(x => x.id === id); if (!t) throw new ApiError(404, 'This transfer no longer exists.'); return t; }
  private own(id: string) { const t = this.find(id); if (t.from.id !== 'H-CITY') throw new ApiError(403, 'Only the sending hospital can change this.'); return t; }
  /** Moves the ambulances that are on the way, a little each time someone looks. */
  private move() {
    const now = Date.now(), min = (now - this.began) / 60000; this.began = now;
    for (const t of this.all) if (t.status === 'on_way' && t.position && t.minutesLeft > 0) {
      const total = lineLength(t.geometry), done = locateOnLine(t.geometry, t.position).km, exact = Math.max(0, (Date.parse(t.times.arrives ?? '') - now) / 60000);
      t.position = pointAt(t.geometry, exact + min > 0 ? done + ((total - done) * min) / (exact + min) : total); t.minutesLeft = Math.ceil(exact); t.kmLeft = this.left(t);
      if (exact <= 0) { t.status = 'arrived'; t.times.arrived = new Date(now).toISOString(); }
    }
  }
  async me() { return { hospital: H('H-CITY'), staffName: 'Sample staff' }; }
  async listHospitals() { return clone(HOSPITALS.filter(h => h.id !== 'H-CITY')); }
  async listTransfers() { this.move(); return clone({ incoming: this.all.filter(t => t.to?.id === 'H-CITY' && t.status !== 'done').sort((a, b) => a.minutesLeft - b.minutesLeft), outgoing: this.all.filter(t => t.from.id === 'H-CITY') }); }
  async findPatient(id: string) { await wait(this.delayMs); return clone(RECORDS.find(r => r.hospitalId.toLowerCase() === id.trim().toLowerCase()) ?? null); }
  async savePatient(p: PatientDetails, id?: string) {
    await wait(this.delayMs);
    const bad = patientError(p); if (bad) throw new ApiError(422, bad);
    if (id) { const t = this.own(id); t.patient = clone(p); return clone(t); }
    const t: Transfer = { ...clone(blank), id: `T-${this.n++}`, status: 'draft', from: H('H-CITY'), patient: clone(p), documents: [] };
    this.all.push(t); return clone(t);
  }
  async addDocument(id: string, u: Upload) { await wait(this.delayMs); const t = this.own(id); t.documents = [...t.documents.filter(d => d.kind !== u.kind || u.kind === 'other'), { id: `d-${Date.now()}-${t.documents.length}`, kind: u.kind, fileName: u.fileName, addedAt: new Date().toISOString(), addedBy: t.from.name }]; return clone(t); }
  async removeDocument(id: string, d: string) { const t = this.own(id); if (t.status !== 'draft') throw new ApiError(422, 'The other hospital already has this document.'); t.documents = t.documents.filter(x => x.id !== d); return clone(t); }
  async askForDocument(id: string) { await wait(this.delayMs); this.find(id); }
  async listAmbulances() { const busy = new Set(this.all.filter(t => !['draft', 'done'].includes(t.status)).map(t => t.ambulance?.id)); return clone(CARS.filter(c => !busy.has(c.id)).sort((a, b) => a.minutesAway - b.minutesAway)); }
  async book(id: string, c: { toHospitalId: string; ambulanceId: string; needIds: string[] }) {
    await wait(this.delayMs);
    const t = this.own(id), to = HOSPITALS.find(h => h.id === c.toHospitalId), a = (await this.listAmbulances()).find(x => x.id === c.ambulanceId);
    if (t.status !== 'draft') throw new ApiError(422, 'This patient has already been sent.');
    if (!hasConsent(t)) throw new ApiError(422, 'Add the consent form first.');
    if (!to || to.id === t.from.id) throw new ApiError(422, 'Choose another hospital.');
    if (!a) throw new ConflictError('That ambulance was just taken. Choose another one.');
    /* The whole trip: from the ambulance to the pickup, then on to the other hospital. */
    const path = tripPath(a.position, t.from.position, to.position);
    if (!path) throw new ApiError(422, 'No road route to that hospital.');
    const ride = Math.round((tripPath(t.from.position, to.position) ?? path).reduce((s, e) => s + arcMinutes(e), 0)) + 3, geometry = pathLine(path), km = lineLength(geometry);
    Object.assign(t, { status: 'accepted', to, ambulance: a, needs: NEED_OPTIONS.filter(n => c.needIds.includes(n.id)).map(n => ({ ...n, note: '', ready: false })), geometry, position: geometry[0] ?? a.position, kmLeft: km, minutesLeft: a.minutesAway + 5 + ride, times: { booked: new Date().toISOString(), arrives: at(a.minutesAway + 5 + ride) } });
    return clone(t);
  }
  async setReady(id: string, needId: string, ready: boolean) { const t = this.find(id), n = t.needs.find(x => x.id === needId); if (t.to?.id !== 'H-CITY') throw new ApiError(403, 'Only the receiving hospital can change this.'); if (!n) throw new ApiError(404, 'This item no longer exists.'); n.ready = ready; return clone(t); }

  /* ---- driver: the same trip, seen from the ambulance before it was accepted ---- */
  private job: DriverJob | null = { id: 'T-101', status: 'requested', urgency: 'critical', from: H('H-SUN'), to: H('H-CITY'), ambulance: CARS[1], times: { booked: at(0) }, needsReady: 5, needsTotal: 8, greenPath: true, greenMinutes: 12, normalMinutes: 21, signals: [], waiting: 'Dr. Sana Kapoor and 2 nurses' };
  async currentJob() { return clone(this.job); }
  async updateJob(id: string, step: DriverStep, greenPath?: boolean) {
    await wait(this.delayMs);
    const j = this.job; if (!j || j.id !== id) throw new ApiError(404, 'This trip has ended.');
    const from = { accept: 'requested', at_pickup: 'accepted', left_pickup: 'at_pickup', arrived: 'on_way', done: 'arrived' }[step];
    if (j.status !== from) throw new ApiError(422, 'This step is out of order. Refresh and try again.');
    const now = new Date().toISOString();
    if (step === 'accept') { j.status = 'accepted'; j.greenPath = greenPath ?? true; }
    if (step === 'at_pickup') { j.status = 'at_pickup'; j.times.reachedPickup = now; }
    if (step === 'left_pickup') { j.status = 'on_way'; j.times.leftPickup = now; j.times.arrives = at(j.greenPath ? j.greenMinutes : j.normalMinutes); }
    if (step === 'arrived') { j.status = 'arrived'; j.times.arrived = now; }
    if (step === 'done') { j.status = 'done'; j.times.leaves = now; const done = clone(j); this.job = null; return done; }
    j.signals = [];
    return clone(j);
  }
  /** With real signals this comes from the traffic authority. Never show green without its confirmation. */
  async sendJobLocation(id: string, fix: GpsFix) {
    const j = this.job; if (!j || j.id !== id || !['accepted', 'on_way'].includes(j.status)) return;
    if (!j.greenPath) { j.signals = []; return; }
    const route = j.status === 'accepted' ? line('CYB', 'RAJ') : line('RAJ', 'MCC'), names = j.status === 'accepted' ? ['CYB', 'IFF', 'SIG', 'RAJ'] : ['RAJ', 'SIG', 'MCC'], here = locateOnLine(route, fix.position).km;
    j.signals = names.slice(1).map(n => ({ n, km: locateOnLine(route, junction(n).position).km - here })).filter(x => x.km > 0.03).map(x => ({ junction: junction(x.n).name, position: junction(x.n).position, state: x.km < 1.2 ? 'green' as const : 'asked' as const }));
  }
}
