import { AGE, NEED, PRIORITY, TYPE, type CareNeed, type Raw } from '@raahi/shared';
import { useRef, useState } from 'react';
import { Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Tick, useRun } from '../components/parts';
import { Button, Card, Choices, ErrorText, Fact, Field, Header, Row, T } from '../components/ui';
import { server } from '../config';
import { useTheme } from '../theme';
import type { Case } from '../useCases';

const list = <T extends object>(o: T) => Object.entries(o) as [keyof T & string, string][];
/** The patient as a code and an age group, then the hospital, then a last look. No names and no documents. */
export function SendFlow({ onDone }: { onDone(c: Case): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [step, setStep] = useState(0), [priority, setPriority] = useState<Raw.ReferralIn['priority'] | null>(null), [reason, setReason] = useState(''), [age, setAge] = useState<string | null>(null), [needs, setNeeds] = useState<CareNeed[]>([]), [other, setOther] = useState(''), [type, setType] = useState<Raw.ReferralIn['ambulance_type'] | null>(null), [contact, setContact] = useState(''), [note, setNote] = useState(''), [found, setFound] = useState<Raw.ShortlistHospital[]>([]), [to, setTo] = useState(''), [checked, setChecked] = useState(false), { busy, error, setError, run } = useRun();
  /* The same number for every try, so that a second tap can never make a second transfer. */
  const id = useRef(`phone-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`), goal = found.find(h => h.id === to), go = (n: number) => { setStep(n); setError(''); setChecked(false); };
  const next = () => {
    const bad = !priority ? 'Choose how urgent it is.' : !reason.trim() ? 'Write the main problem.' : !age ? 'Choose the age group.' : needs.includes('other') && !other.trim() ? 'Write what else is needed.' : !type ? 'Choose the kind of ambulance.' : !contact.trim() ? 'Write who to call at your hospital, for example “Emergency desk”.' : '';
    if (bad) return setError(bad);
    void run(async () => { setFound((await server.shortlist(needs)).hospitals); go(1); });
  };
  const send = () => void run(async () => onDone(await server.createCase({ priority: priority!, reason: reason.trim(), needs, other_need: needs.includes('other') ? other.trim() : null, age_group: age as Raw.ReferralIn['age_group'], ambulance_type: type!, receiving_hospital: to, contact_person: contact.trim(), note: note.trim() || null, staff_confirmed: checked, request_id: id.current })));
  return <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingTop: inset.top + 12, paddingBottom: 20 }}><Header onBack={step ? () => go(step - 1) : undefined} title={['Send a patient', 'Where to?', 'Check and send'][step]} sub={`Step ${step + 1} of 3`} />
    <View style={{ paddingHorizontal: 16, gap: 14 }}>
      {step === 0 && <><T>No names, phone numbers, addresses or ID numbers. The patient gets a code.</T><T kind="bold">How urgent?</T><Choices items={list(PRIORITY)} value={priority} onChange={v => setPriority(v as Raw.ReferralIn['priority'])} /><Field label="Main problem" autoCapitalize="sentences" maxLength={200} value={reason} onChangeText={setReason} />
        <T kind="bold">Age group</T><Choices items={list(AGE)} value={age} onChange={setAge} /><View><T kind="bold">What must the hospital have?</T>{list(NEED).map(([k, l]) => <Tick key={k} on={needs.includes(k as CareNeed)} label={l} onPress={() => setNeeds(n => (n.includes(k as CareNeed) ? n.filter(x => x !== k) : [...n, k as CareNeed]))} />)}</View>
        {needs.includes('other') && <Field label="What else is needed?" maxLength={80} value={other} onChangeText={setOther} />}<T kind="bold">Which ambulance?</T><Choices items={list(TYPE)} value={type} onChange={v => setType(v as Raw.ReferralIn['ambulance_type'])} /><Field label="Who can they call at your hospital?" placeholder="Emergency desk" maxLength={80} value={contact} onChangeText={setContact} /><Field label="Note for the hospital. Optional" autoCapitalize="sentences" maxLength={500} value={note} onChangeText={setNote} /></>}
      {step === 1 && <>{found.map(h => <Pressable key={h.id} accessibilityRole="radio" accessibilityState={{ checked: h.id === to }} onPress={() => setTo(h.id)}><Card style={{ borderWidth: 2, borderColor: h.id === to ? t.blue : 'transparent' }}><Row style={{ justifyContent: 'space-between' }}><T kind="bold" style={{ flex: 1 }}>{h.name}</T><T kind="bold">{h.estimate ? `${Math.round(h.estimate.minutes)} min` : 'Not known'}</T></Row><T kind="small">{h.matches ? 'Has what you asked for' : h.missing.length ? `Missing: ${h.missing.map(n => NEED[n]).join(', ')}` : 'Not known if it has what you need. Call them.'}</T></Card></Pressable>)}<T kind="small">Beds and equipment are what each hospital told RAAHI. The minutes are assumed for ordinary cars, without live traffic.</T></>}
      {step === 2 && <><Card><Fact label="Urgency" value={priority ? PRIORITY[priority] : ''} /><Fact label="Problem" value={reason} /><Fact label="Age" value={age ? AGE[age] : ''} /><Fact label="Needs" value={needs.map(n => (n === 'other' ? other : NEED[n])).join(', ') || 'Nothing special'} /><Fact label="Ambulance" value={type ? TYPE[type] : ''} /><Fact label="To" value={goal?.name ?? ''} /><Fact label="Contact" value={contact} last /></Card><Tick on={checked} label="I checked this. It has no name, phone number or ID number." onPress={() => setChecked(!checked)} /></>}
      <ErrorText>{error}</ErrorText><Button label={busy ? 'Please wait' : ['Next: hospital', 'Next: check', 'Send the request'][step]} disabled={busy || (step === 1 && !to) || (step === 2 && !checked)} onPress={step === 0 ? next : step === 1 ? () => go(2) : send} />
    </View></ScrollView>;
}
