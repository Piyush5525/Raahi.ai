import { hasConsent, TRANSFER_LABEL, type Hospital, type Transfer } from '@raahi/shared';
import { useState } from 'react';
import { Pressable, ScrollView, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Card, Icon, Row, Tag, T } from '../components/ui';
import { FONT, useTheme } from '../theme';
import { time, who } from './common';

interface Props { me: { hospital: Hospital; staffName: string }; incoming: Transfer[]; outgoing: Transfer[]; onOpen(t: Transfer): void; onAdd(): void; onSignOut(): void }
export function PatientsScreen({ me, incoming, outgoing, onOpen, onAdd, onSignOut }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets(), [q, setQ] = useState(''), hit = (x: Transfer) => `${x.patient.name} ${x.patient.hospitalId}`.toLowerCase().includes(q.trim().toLowerCase());
  const groups: [string, Transfer[], (x: Transfer) => string][] = [
    ['Your drafts', outgoing.filter(x => x.status === 'draft'), x => (hasConsent(x) ? 'Ready to send' : 'Consent form missing')],
    ['Sent by you', outgoing.filter(x => x.status !== 'draft'), x => `To ${x.to?.name}, arrives ${time(x.times.arrives)}`],
    ['Coming to you', incoming, x => `From ${x.from.name}, arrives ${time(x.times.arrives)}`]];
  return <View style={{ flex: 1, paddingTop: inset.top + 18 }}>
    <Row style={{ paddingHorizontal: 16, paddingBottom: 12, justifyContent: 'space-between' }}><View style={{ flex: 1 }}><T kind="title">Patients</T><T kind="soft">{me.hospital.name}, {me.staffName}</T></View><Button kind="plain" label="Sign out" size={15} style={{ minHeight: 48 }} onPress={onSignOut} /></Row>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingHorizontal: 14, paddingBottom: 14, gap: 10 }}>
      <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 2 }}><Icon name="search" color={t.soft} /><TextInput accessibilityLabel="Find a patient by name or hospital ID" placeholder="Name or hospital ID" placeholderTextColor={t.soft} value={q} onChangeText={setQ} style={{ flex: 1, minHeight: 52, fontSize: 17, fontFamily: FONT.regular, color: t.ink }} /></Card>
      {groups.map(([name, list, note]) => { const l = list.filter(hit); return l.length > 0 && <View key={name} style={{ gap: 8 }}><T kind="bold" style={{ marginTop: 6 }}>{name}</T>{l.map(x => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={`${who(x)}, ${TRANSFER_LABEL[x.status]}`} onPress={() => onOpen(x)}><Card style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><View style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: t.fill, alignItems: 'center', justifyContent: 'center' }}><T color={t.blue} style={{ fontFamily: FONT.head }}>{x.patient.name.split(' ').map(w => w[0]).slice(0, 2).join('')}</T></View><View style={{ flex: 1 }}><T kind="bold">{who(x)}</T><T kind="small">{note(x)}</T></View><Tag text={TRANSFER_LABEL[x.status]} tone={x.status === 'on_way' || x.status === 'arrived' ? 'good' : x.status === 'draft' ? 'plain' : 'warn'} /></Card></Pressable>)}</View>; })}
      {![...incoming, ...outgoing].some(hit) && <T>{q ? 'No patient matches. Check the spelling, or add the patient.' : 'No patients yet. Add one to send them to another hospital.'}</T>}
    </ScrollView>
    <View style={{ paddingHorizontal: 14, gap: 6 }}><Button icon="plus" label="Add a patient" onPress={onAdd} /><T kind="small" style={{ textAlign: 'center' }}>Only hospital and clinic staff can add or change records.</T></View>
  </View>;
}
