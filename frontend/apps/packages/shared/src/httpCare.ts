import { ApiError, ConflictError } from './api';
import type { Ambulance, CareApi, DriverJob, DriverStep, Hospital, PatientDetails, Transfer, Upload } from './care';
import type { GpsFix } from './types';

/** The hospital and driver calls to FastAPI. See docs/API-HOSPITAL.md. */
export class HttpCareApi implements CareApi {
  private token: string | null = null;
  constructor(private base: string) { this.base = base.replace(/\/$/, ''); }
  setToken(t: string | null) { this.token = t; }
  private async call<T>(method: string, path: string, body?: unknown): Promise<T> {
    const form = typeof FormData !== 'undefined' && body instanceof FormData, stop = new AbortController(), timer = setTimeout(() => stop.abort(), form ? 60000 : 12000);
    try {
      const res = await fetch(this.base + path, { method, signal: stop.signal, headers: { ...(body === undefined || form ? {} : { 'Content-Type': 'application/json' }), ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}) }, body: body === undefined ? undefined : form ? (body as FormData) : JSON.stringify(body) });
      if (!res.ok) { const d = await res.json().catch(() => null) as { detail?: unknown } | null; if (res.status === 409) throw new ConflictError(typeof d?.detail === 'string' ? d.detail : 'Someone changed this first. Try again.'); throw new ApiError(res.status, typeof d?.detail === 'string' ? d.detail : res.status === 403 ? 'Your account cannot do this.' : 'Something went wrong. Try again.'); }
      return (res.status === 204 ? undefined : await res.json()) as T;
    } finally { clearTimeout(timer); }
  }
  private at(id: string, rest = '') { return `/transfers/${encodeURIComponent(id)}${rest}`; }
  me() { return this.call<{ hospital: Hospital; staffName: string }>('GET', '/me'); }
  listHospitals() { return this.call<Hospital[]>('GET', '/hospitals'); }
  listTransfers() { return this.call<{ incoming: Transfer[]; outgoing: Transfer[] }>('GET', '/transfers'); }
  /** The ID goes in the body, so it never ends up in server address logs. */
  findPatient(hospitalId: string) { return this.call<PatientDetails | null>('POST', '/patients/lookup', { hospitalId }); }
  savePatient(p: PatientDetails, id?: string) { return id ? this.call<Transfer>('PUT', this.at(id, '/patient'), p) : this.call<Transfer>('POST', '/transfers', p); }
  addDocument(id: string, u: Upload) { const f = new FormData(); f.append('kind', u.kind); (f as unknown as { append(k: string, v: unknown): void }).append('file', u.file); return this.call<Transfer>('POST', this.at(id, '/documents'), f); }
  removeDocument(id: string, d: string) { return this.call<Transfer>('DELETE', this.at(id, `/documents/${encodeURIComponent(d)}`)); }
  askForDocument(id: string) { return this.call<void>('POST', this.at(id, '/document-requests')); }
  listAmbulances() { return this.call<Ambulance[]>('GET', '/ambulances'); }
  book(id: string, c: { toHospitalId: string; ambulanceId: string; needIds: string[] }) { return this.call<Transfer>('POST', this.at(id, '/book'), c); }
  setReady(id: string, need: string, ready: boolean) { return this.call<Transfer>('POST', this.at(id, `/needs/${encodeURIComponent(need)}`), { ready }); }
  currentJob() { return this.call<DriverJob | null>('GET', '/driver/job'); }
  updateJob(id: string, step: DriverStep, greenPath?: boolean) { return this.call<DriverJob>('POST', `/driver/job/${encodeURIComponent(id)}`, { step, greenPath }); }
  sendJobLocation(id: string, fix: GpsFix) { return this.call<void>('POST', `/driver/job/${encodeURIComponent(id)}/location`, fix); }
}
