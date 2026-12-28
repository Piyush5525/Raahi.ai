import { describe, expect, it } from 'vitest';
import { ConflictError, EMPTY_PATIENT, hasConsent, junction, patientError } from '../src';
import { SampleCareApi } from './fakes/sampleCare';

const details = { ...EMPTY_PATIENT, name: 'A Test', age: '50', problem: 'Fever', allergies: 'None known' };
const file = (kind: 'consent' | 'id_card') => ({ kind, fileName: `${kind}.pdf`, file: null });
const fix = (id: string) => ({ position: junction(id).position, accuracyM: 5, timestamp: new Date().toISOString() });

describe('sending a patient', () => {
  it('fills the form from hospital records, or says there is no match', async () => {
    const c = new SampleCareApi(0);
    expect((await c.findPatient(' ch-20418 '))?.name).toBe('Farah Siddiqui'); expect(await c.findPatient('nope')).toBeNull();
  });
  it('checks the details staff must not skip', () => {
    expect(patientError(details)).toBe(''); expect(patientError({ ...details, allergies: '' })).toContain('allergies'); expect(patientError({ ...details, age: '130' })).toContain('age'); expect(patientError({ ...details, bloodPressure: 'high' })).toContain('120/80');
  });
  it('cannot be booked without a consent form, then uses the ambulance the hospital chose', async () => {
    const c = new SampleCareApi(0), t = await c.savePatient(details), choice = { toHospitalId: 'H-PALM', ambulanceId: 'A-03', needIds: ['icu', 'blood'] };
    await expect(c.book(t.id, choice)).rejects.toThrow('consent');
    expect(hasConsent(await c.addDocument(t.id, file('consent')))).toBe(true);
    const b = await c.book(t.id, choice);
    expect(b.ambulance?.id).toBe('A-03'); expect(b.to?.id).toBe('H-PALM'); expect(b.needs.map(n => n.id)).toEqual(['icu', 'blood']);
    expect((await c.listAmbulances()).some(a => a.id === 'A-03')).toBe(false);
    await expect(c.removeDocument(t.id, b.documents[0].id)).rejects.toThrow('already has');
  });
  it('never gives one ambulance to two patients', async () => {
    const c = new SampleCareApi(0), a = await c.savePatient(details), b = await c.savePatient(details);
    for (const t of [a, b]) await c.addDocument(t.id, file('consent'));
    await c.book(a.id, { toHospitalId: 'H-PALM', ambulanceId: 'A-15', needIds: [] });
    await expect(c.book(b.id, { toHospitalId: 'H-PALM', ambulanceId: 'A-15', needIds: [] })).rejects.toBeInstanceOf(ConflictError);
  });
});
describe('receiving a patient', () => {
  it('lists the nearest arrival first and lets only the receiver mark things ready', async () => {
    const c = new SampleCareApi(0), { incoming } = await c.listTransfers();
    expect(incoming.map(t => t.id)).toEqual(['T-101', 'T-102']);
    expect((await c.setReady('T-101', 'icu', true)).needs.filter(n => n.ready)).toHaveLength(6);
    const t = await c.savePatient(details); await expect(c.setReady(t.id, 'icu', true)).rejects.toThrow('receiving');
  });
  it('does not let a hospital edit another hospital’s records', async () => { await expect(new SampleCareApi(0).savePatient(details, 'T-101')).rejects.toThrow('sending'); });
});
describe('driver', () => {
  it('sees the trip and urgency, never the patient’s details', async () => {
    const text = JSON.stringify(await new SampleCareApi(0).currentJob());
    for (const secret of ['Meera', 'Penicillin', 'ecg', '150/95', 'Arjun']) expect(text).not.toContain(secret);
    expect(text).toContain('critical');
  });
  it('goes through the trip in order', async () => {
    const c = new SampleCareApi(0); await expect(c.updateJob('T-101', 'arrived')).rejects.toThrow('order');
    for (const s of ['accept', 'at_pickup', 'left_pickup', 'arrived'] as const) await c.updateJob('T-101', s);
    expect((await c.updateJob('T-101', 'done')).times.arrived).toBeTruthy(); expect(await c.currentJob()).toBeNull();
  });
  it('shows signals only on a Green Path', async () => {
    const c = new SampleCareApi(0); await c.updateJob('T-101', 'accept', true); await c.sendJobLocation('T-101', fix('CYB'));
    expect((await c.currentJob())?.signals.map(s => s.state)).toEqual(['asked', 'asked', 'asked']);
    const n = new SampleCareApi(0); await n.updateJob('T-101', 'accept', false); await n.sendJobLocation('T-101', fix('CYB')); expect((await n.currentJob())?.signals).toEqual([]);
  });
});
