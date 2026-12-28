import { AMBULANCE_LABEL, DOCUMENT_LABEL, errorText, type Transfer } from '@raahi/shared';
import { useState } from 'react';
import { Linking, Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Card, Fact, Header, Row, T, Tile } from '../components/ui';
import { care } from '../config';
import { DEEP, FONT, RED, SOLID, useTheme } from '../theme';
import { call, time, who } from './common';

const TABS = ['Patient', 'Documents', 'Driver'] as const;
export function CaseScreen({ transfer: c, mine, onBack, onToast }: { transfer: Transfer; mine: boolean; onBack(): void; onToast(m: string): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [tab, setTab] = useState<(typeof TABS)[number]>('Patient'), p = c.patient, a = c.ambulance;
  const o2 = Number(p.oxygen), pulse = Number(p.pulse), sys = Number(p.bloodPressure.split('/')[0]), adult = Number(p.age) >= 18;
  /* Only plain adult ranges are flagged. Staff decide what the numbers mean. */
  const readings: [string, string, boolean][] = [[p.oxygen && `${p.oxygen}%`, 'Oxygen', !!o2 && o2 < 94], [p.pulse, 'Pulse per minute', adult && !!pulse && (pulse > 100 || pulse < 50)], [p.bloodPressure, 'Blood pressure', adult && !!sys && (sys >= 140 || sys < 90)]];
  const ask = async () => { try { await care.askForDocument(c.id); onToast(`${c.from.name} has been asked`); } catch (e) { onToast(errorText(e)); } };
  return <ScrollView contentContainerStyle={{ paddingTop: inset.top + 18, paddingBottom: 14, gap: 12 }}>
    <Header onBack={onBack} title={who(c)} sub={mine ? `To ${c.to?.name}, arrives ${time(c.times.arrives)}` : `From ${c.from.name}, arrives ${time(c.times.arrives)}`} />
    <Card style={{ marginHorizontal: 14, borderRadius: 26, padding: 4, flexDirection: 'row' }}>{TABS.map(x => <Pressable key={x} accessibilityRole="tab" accessibilityState={{ selected: tab === x }} onPress={() => setTab(x)} style={{ flex: 1, minHeight: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: tab === x ? SOLID : 'transparent' }}><T kind="bold" color={tab === x ? '#fff' : t.ink} style={{ fontSize: 16 }}>{x}</T></Pressable>)}</Card>
    <View style={{ paddingHorizontal: 14, gap: 12 }}>
      {tab === 'Patient' && <>
        <View style={{ backgroundColor: p.urgency === 'critical' ? RED : DEEP, borderRadius: 18, padding: 16 }}><T color="#fff" style={{ fontFamily: FONT.head, fontSize: 22, lineHeight: 27 }}>{{ critical: 'Critical', urgent: 'Urgent', stable: 'Stable' }[p.urgency]}</T><T color="#fff">{p.problem}</T></View>
        <Row>{readings.map(([v, l, odd]) => <Card key={l} style={{ flex: 1, padding: 12, borderRadius: 16, ...(odd ? { backgroundColor: t.status.closed[1] } : {}) }}><T style={{ fontFamily: FONT.head, fontSize: 23, lineHeight: 28 }}>{v || '--'}</T><T kind="small" color={odd ? t.status.closed[0] : undefined}>{l}</T></Card>)}</Row>
        <T kind="small">Entered by {c.from.name}</T>
        <Card style={{ paddingVertical: 4 }}><Fact label="Allergies" value={p.allergies} color={/^none/i.test(p.allergies) ? undefined : t.status.closed[0]} /><Fact label="Blood group" value={p.bloodGroup} /><Fact label="Conditions" value={p.conditions} /><Fact label="Treatment given" value={p.treatmentGiven} /><Fact label="Family contact" value={p.familyContact} /><Fact label="Hospital ID" value={p.hospitalId} last /></Card>
      </>}
      {tab === 'Documents' && <>
        <Card style={{ paddingVertical: 4 }}>{c.documents.map((d, i) => <Row key={d.id} style={{ minHeight: 68, gap: 12, borderTopWidth: i ? 1 : 0, borderColor: t.line }}><Tile name="doc" /><View style={{ flex: 1 }}><T kind="bold">{DOCUMENT_LABEL[d.kind]}</T><T kind="small">{d.addedBy}, {time(d.addedAt)}</T></View><Button kind="plain" label="Open" size={15} style={{ minHeight: 48 }} a11y={`Open ${DOCUMENT_LABEL[d.kind]}`} onPress={() => (d.url ? void Linking.openURL(d.url) : onToast('This document has no file to open'))} /></Row>)}{!c.documents.length && <T style={{ paddingVertical: 12 }}>No documents yet.</T>}</Card>
        {!mine && <Button kind="outline" label={`Ask ${c.from.name} for a document`} size={16} onPress={() => void ask()} />}
        <T kind="small">Only staff on this case can open these.</T>
      </>}
      {tab === 'Driver' && (a ? <>
        <Row style={{ gap: 14 }}><View style={{ width: 68, height: 68, borderRadius: 34, backgroundColor: SOLID, alignItems: 'center', justifyContent: 'center' }}><T color="#fff" style={{ fontFamily: FONT.head, fontSize: 25, lineHeight: 31 }}>{a.driver.split(' ').map(w => w[0]).join('')}</T></View><View><T kind="title" style={{ fontSize: 23, lineHeight: 28 }}>{a.driver}</T><T kind="soft">Driver</T></View></Row>
        <Button icon="phone" label="Call driver" onPress={() => call(a.phone, a.driver)} />
        <Card style={{ paddingVertical: 4 }}><Fact label="Vehicle" value={a.name} /><Fact label="Number plate" value={a.plate} /><Fact label="Type" value={AMBULANCE_LABEL[a.type]} /><Fact label="Paramedic" value={a.paramedic} /><Fact label="Reached pickup" value={time(c.times.reachedPickup)} /><Fact label="Left pickup" value={time(c.times.leftPickup)} /><Fact label={c.times.arrived ? 'Arrived' : 'Arrives'} value={`${time(c.times.arrived ?? c.times.arrives)}, ${c.to?.gate ?? ''}`} color={t.status.open[0]} /><Fact label="Leaves, about" value={time(c.times.leaves)} last /></Card>
      </> : <T>No ambulance yet.</T>)}
    </View>
  </ScrollView>;
}
