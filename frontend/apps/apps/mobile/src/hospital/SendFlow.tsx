import { AMBULANCE_LABEL, DOCUMENT_LABEL, EMPTY_PATIENT, errorText, hasConsent, NEED_OPTIONS, patientError, URGENCY_LABEL, type Ambulance, type DocumentKind, type Hospital, type PatientDetails, type Transfer, type Urgency } from '@raahi/shared';
import * as DocumentPicker from 'expo-document-picker';
import * as ImagePicker from 'expo-image-picker';
import { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Card, Choices, ErrorText, Field, Header, Icon, Row, T, Tile } from '../components/ui';
import { care } from '../config';
import { FONT, SOLID, useTheme } from '../theme';
import { time } from './common';

const STEPS = ['Patient', 'Documents', 'Ambulance'], KINDS: DocumentKind[] = ['consent', 'id_card', 'ecg', 'insurance', 'prescriptions', 'other'];
/** Three steps: patient details, documents, then the hospital chooses the ambulance. */
export function SendFlow({ from, draft, onChange, onClose }: { from: Hospital; draft?: Transfer; onChange(t: Transfer): void; onClose(sent?: Transfer): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [step, setStep] = useState(draft ? 1 : 0), [tr, setTr] = useState<Transfer | undefined>(draft), [p, setP] = useState<PatientDetails>(draft?.patient ?? EMPTY_PATIENT);
  const [note, setNote] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [hospitals, setHospitals] = useState<Hospital[]>([]), [cars, setCars] = useState<Ambulance[]>([]), [to, setTo] = useState(''), [carId, setCarId] = useState(''), [needs, setNeeds] = useState<string[]>([]);
  const run = async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); } };
  const keep = (x: Transfer) => { setTr(x); onChange(x); }, go = (n: number) => { setStep(n); setError(''); };
  const loadCars = async () => { const l = await care.listAmbulances(); setCars(l); setCarId(id => (l.some(c => c.id === id) ? id : '')); };
  useEffect(() => { if (step !== 2) return; void run(async () => { setHospitals(await care.listHospitals()); await loadCars(); }); const h = setInterval(() => void loadCars().catch(() => {}), 10000); return () => clearInterval(h); }, [step]);

  const set = (k: keyof PatientDetails) => (v: string) => setP(o => ({ ...o, [k]: v }));
  const find = () => run(async () => { if (!p.hospitalId.trim()) return setError('Type a hospital ID first.'); const r = await care.findPatient(p.hospitalId); if (r) { setP(r); setNote('Filled from your records. Check it before you send.'); } else setNote('No record with that ID. Enter the details below.'); });
  const saveDetails = () => { const bad = patientError(p); if (bad) return setError(bad); void run(async () => { keep(await care.savePatient(p, tr?.id)); go(1); }); };
  const upload = (kind: DocumentKind, camera: boolean) => run(async () => {
    if (!tr) return;
    let f: { uri: string; name: string; type: string } | null = null;
    if (camera) { if (!(await ImagePicker.requestCameraPermissionsAsync()).granted) return setError('Camera access is off. Allow it in your phone settings, or upload a file.'); const r = await ImagePicker.launchCameraAsync({ quality: 0.8 }), a = r.canceled ? null : r.assets[0]; if (a) f = { uri: a.uri, name: a.fileName ?? `${kind}.jpg`, type: a.mimeType ?? 'image/jpeg' }; }
    else { const r = await DocumentPicker.getDocumentAsync({ type: ['application/pdf', 'image/*'], copyToCacheDirectory: true }), a = r.canceled ? null : r.assets[0]; if (a) { if ((a.size ?? 0) > 20e6) return setError('That file is over 20 MB. Choose a smaller one.'); f = { uri: a.uri, name: a.name, type: a.mimeType ?? 'application/octet-stream' }; } }
    if (f) keep(await care.addDocument(tr.id, { kind, fileName: f.name, file: f }));
  });
  const send = () => { const bad = !to ? 'Choose where the patient is going.' : !carId ? 'Choose an ambulance.' : ''; if (bad || !tr) return setError(bad); void run(async () => { try { const x = await care.book(tr.id, { toHospitalId: to, ambulanceId: carId, needIds: needs }); onChange(x); onClose(x); } catch (e) { await loadCars().catch(() => {}); throw e; } }); };
  const back = () => (step === 0 || (step === 1 && draft) ? onClose() : go(step - 1)), consent = !!tr && hasConsent(tr);
  const F = (label: string, k: keyof PatientDetails, extra: object = {}) => <View style={{ flex: 1 }}><Field label={label} value={p[k]} onChangeText={set(k)} {...extra} /></View>;

  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1, backgroundColor: t.page, paddingTop: inset.top + 18 }}>
    <Header onBack={back} title={['Add a patient', 'Documents', 'Book the ambulance'][step]} sub={step ? `${p.name}, ${URGENCY_LABEL[p.urgency].toLowerCase()}` : from.name} />
    <Row style={{ paddingHorizontal: 16, paddingBottom: 12, gap: 6 }}>{STEPS.map((s, i) => <View key={s} accessible accessibilityLabel={`Step ${i + 1}, ${s}${i === step ? ', current' : ''}`} style={{ flex: 1, borderTopWidth: 5, borderColor: i <= step ? '#5d63e9' : t.line, paddingTop: 6 }}><T kind="small" color={i <= step ? t.ink : t.soft} style={{ fontFamily: FONT.bold }}>{s}</T></View>)}</Row>
    <ScrollView key={step} keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingHorizontal: 14, paddingBottom: 14, gap: 12 }}>
      {step === 0 && <Card style={{ gap: 12 }}>
        <Row style={{ alignItems: 'flex-end' }}>{F('Hospital ID', 'hospitalId', { autoCapitalize: 'characters', placeholder: 'CH-20418' })}<Button kind="plain" label="Find" size={16} disabled={busy} onPress={() => void find()} /></Row>
        {!!note && <T kind="small" accessibilityLiveRegion="polite" color={t.status.open[0]} style={{ fontFamily: FONT.bold }}>{note}</T>}
        {F('Full name', 'name', { autoCapitalize: 'words' })}
        <Row>{F('Age', 'age', { keyboardType: 'number-pad' })}{F('Blood group', 'bloodGroup')}</Row>
        {F('Main problem', 'problem', { autoCapitalize: 'sentences' })}{F('Allergies', 'allergies', { autoCapitalize: 'sentences', placeholder: 'None known' })}
        <Row>{F('Oxygen %', 'oxygen', { keyboardType: 'number-pad' })}{F('Pulse', 'pulse', { keyboardType: 'number-pad' })}{F('BP', 'bloodPressure', { placeholder: '120/80' })}</Row>
        {F('Conditions', 'conditions', { autoCapitalize: 'sentences' })}{F('Treatment given', 'treatmentGiven', { autoCapitalize: 'sentences' })}{F('Family contact', 'familyContact', { autoCapitalize: 'words' })}
        <T kind="small" color={t.ink} style={{ fontFamily: FONT.bold }}>How urgent?</T><Choices<Urgency> items={Object.entries(URGENCY_LABEL) as [Urgency, string][]} value={p.urgency} onChange={u => setP(o => ({ ...o, urgency: u }))} />
      </Card>}
      {step === 1 && tr && <>
        <Card style={{ paddingVertical: 4 }}>{KINDS.map((k, i) => { const d = tr.documents.filter(x => x.kind === k).at(-1); return <Row key={k} style={{ minHeight: 72, gap: 12, borderTopWidth: i ? 1 : 0, borderColor: t.line }}><Tile name={d ? 'check' : 'doc'} /><View style={{ flex: 1 }}><T kind="bold" style={{ fontSize: 16 }}>{DOCUMENT_LABEL[k]}</T><T kind="small" numberOfLines={1} color={d ? t.status.open[0] : k === 'consent' ? t.status.partial[0] : undefined}>{d ? `Added ${time(d.addedAt)}` : k === 'consent' ? 'Needed before you send' : 'Optional'}</T></View>{d ? <Button kind="plain" label="Remove" size={15} style={{ minHeight: 48 }} a11y={`Remove ${DOCUMENT_LABEL[k]}`} disabled={busy} onPress={() => void run(async () => keep(await care.removeDocument(tr.id, d.id)))} /> : <Row style={{ gap: 6 }}><Button kind="plain" icon="camera" a11y={`Scan ${DOCUMENT_LABEL[k]}`} style={{ minHeight: 48, paddingHorizontal: 12 }} disabled={busy} onPress={() => void upload(k, true)} /><Button kind="plain" icon="upload" a11y={`Upload ${DOCUMENT_LABEL[k]}`} style={{ minHeight: 48, paddingHorizontal: 12 }} disabled={busy} onPress={() => void upload(k, false)} /></Row>}</Row>; })}</Card>
        <View style={{ backgroundColor: t.status.partial[1], borderRadius: 18, padding: 14 }}><T color={t.status.partial[0]} style={{ fontFamily: FONT.bold }}>Who can see these</T><T color={t.status.partial[0]}>Staff on this case at {from.name} and the hospital you choose next. The driver sees only the trip and how urgent it is.</T></View>
      </>}
      {step === 2 && <>
        <Card style={{ gap: 10 }}><T kind="bold">Where is {p.name} going?</T><Choices items={hospitals.map(h => [h.id, h.name] as [string, string])} value={to} onChange={v => { setTo(v); setError(''); }} />{!!to && <T kind="small">{(h => h && `${h.area}, ${h.gate}`)(hospitals.find(h => h.id === to))}</T>}</Card>
        <Card style={{ gap: 4 }}><T kind="bold">Choose an ambulance</T>{cars.map(c => <Pressable key={c.id} accessibilityRole="radio" accessibilityState={{ checked: c.id === carId }} accessibilityLabel={`${c.name}, ${AMBULANCE_LABEL[c.type]}, ${c.minutesAway} minutes away`} onPress={() => { setCarId(c.id); setError(''); }} style={{ minHeight: 64, flexDirection: 'row', alignItems: 'center', gap: 12, borderTopWidth: 1, borderColor: t.line }}><View style={{ width: 24, height: 24, borderRadius: 12, borderWidth: c.id === carId ? 7 : 2.5, borderColor: c.id === carId ? SOLID : t.edge }} /><View style={{ flex: 1 }}><T kind="bold" style={{ fontSize: 16 }}>{c.name}</T><T kind="small">{c.driver}, {AMBULANCE_LABEL[c.type].toLowerCase()}</T></View><T style={{ fontFamily: FONT.head, fontSize: 20, lineHeight: 25 }}>{c.minutesAway} min</T></Pressable>)}{!cars.length && <T>{busy ? 'Finding ambulances' : 'No ambulance is free right now. This list updates by itself.'}</T>}</Card>
        <Card style={{ gap: 10 }}><T kind="bold">What should they prepare?</T><T kind="small">{needs.length} chosen</T><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{NEED_OPTIONS.map(n => { const on = needs.includes(n.id); return <Pressable key={n.id} accessibilityRole="checkbox" accessibilityState={{ checked: on }} accessibilityLabel={n.label} onPress={() => setNeeds(l => (on ? l.filter(x => x !== n.id) : [...l, n.id]))} style={{ minHeight: 46, borderRadius: 23, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: on ? SOLID : t.fill }}>{on && <Icon name="check" size={16} color="#fff" width={3} />}<T color={on ? '#fff' : t.ink} style={{ fontFamily: FONT.bold, fontSize: 15 }}>{n.label}</T></Pressable>; })}</View></Card>
      </>}
    </ScrollView>
    <View style={{ paddingHorizontal: 14, paddingTop: 8, paddingBottom: inset.bottom + 14, gap: 8 }}><ErrorText>{error}</ErrorText>
      {step === 0 && <Button label={busy ? 'Please wait' : 'Next: documents'} disabled={busy} onPress={saveDetails} />}
      {step === 1 && <>{!consent && <T kind="small" style={{ textAlign: 'center' }}>Add the consent form to continue</T>}<Button label={busy ? 'Please wait' : 'Next: ambulance'} disabled={busy || !consent} onPress={() => go(2)} /></>}
      {step === 2 && <Button label={busy ? 'Please wait' : 'Send patient and ambulance'} disabled={busy} onPress={send} />}
    </View>
  </KeyboardAvoidingView>;
}
