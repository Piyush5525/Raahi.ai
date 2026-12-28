import { roadLine, type DriverJob } from '@raahi/shared';
import { useMemo, useState } from 'react';
import { Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Card, CheckBox, ErrorText, Icon, Row, T } from '../components/ui';
import { DEEP, FONT, GREEN, useTheme } from '../theme';
import { time, UrgencyTag } from '../hospital/common';

/** A new trip. The driver sees where to go and how urgent it is, never the patient's records. */
export function RequestScreen({ job: j, busy, error, onAccept }: { job: DriverJob; busy: boolean; error: string; onAccept(green: boolean): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [green, setGreen] = useState(true), trip = useMemo(() => roadLine(j.from.position, j.to.position), [j.id]);
  const option = (on: boolean, title: string, note: string, mins: number, pick: () => void) => <Pressable accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={pick} style={{ minHeight: 70, borderRadius: 20, borderWidth: 3, borderColor: on ? GREEN : t.line, backgroundColor: on ? t.status.open[1] : t.bg, paddingHorizontal: 16, flexDirection: 'row', alignItems: 'center', gap: 12 }}><View style={{ flex: 1 }}><T kind="bold" style={{ fontSize: 18 }}>{title}</T><T kind="small" color={t.ink}>{note}</T></View><T style={{ fontFamily: FONT.head, fontSize: 26, lineHeight: 31 }}>{mins} min</T></Pressable>;
  return <View style={{ flex: 1, backgroundColor: t.bg }}>
    <View style={{ height: '40%' }}><RaahiMap mode="route" vehicle position={j.ambulance.position} pin={undefined} destination={j.to.position} route={{ id: j.id, via: '', geometry: trip, steps: [], distanceKm: 0, etaMinutes: 0, restrictions: [] }} top={inset.top + 80} bottom={40} />
      <View style={{ position: 'absolute', top: inset.top + 10, left: 14, right: 14, backgroundColor: DEEP, borderRadius: 20, padding: 14, flexDirection: 'row', alignItems: 'center' }}><View style={{ flex: 1 }}><T color="#fff" style={{ fontFamily: FONT.head, fontSize: 21, lineHeight: 26 }}>New trip</T><T kind="small" color="#fff">{j.ambulance.name}, {j.ambulance.driver}</T></View><UrgencyTag u={j.urgency} /></View></View>
    <ScrollView style={{ flex: 1, marginTop: -26, backgroundColor: t.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28 }} contentContainerStyle={{ padding: 16, gap: 12 }}>
      {([['Pickup', j.from, '#5d63e9'], ['Destination', j.to, '#d93636']] as const).map(([l, h, c]) => <Row key={l} style={{ gap: 14 }}><View style={{ width: 18, height: 18, borderRadius: 9, borderWidth: 5, borderColor: c }} /><View style={{ flex: 1 }}><T kind="small">{l}</T><T kind="bold" style={{ fontSize: 18 }}>{h.name}, {h.gate}</T><T kind="small">{h.area}</T></View></Row>)}
      <T kind="bold">After pickup, go by</T>
      {option(green, 'Green Path', 'Signals asked to clear ahead of you', j.greenMinutes, () => setGreen(true))}{option(!green, 'Normal route', 'Regular traffic', j.normalMinutes, () => setGreen(false))}
      <T kind="small">Both hospitals see your live location until you end the trip.</T>
    </ScrollView>
    <View style={{ padding: 16, paddingBottom: inset.bottom + 16, gap: 8 }}><ErrorText>{error}</ErrorText><Button kind="go" label={busy ? 'Please wait' : 'Accept and drive to pickup'} disabled={busy} size={19} style={{ minHeight: 64, borderRadius: 20 }} onPress={() => onAccept(green)} /></View>
  </View>;
}
export function PickupScreen({ job: j, busy, error, onLeave }: { job: DriverJob; busy: boolean; error: string; onLeave(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets();
  return <View style={{ flex: 1, backgroundColor: t.page, padding: 16, paddingTop: inset.top + 24, paddingBottom: inset.bottom + 16, gap: 14 }}>
    <T kind="title" style={{ fontSize: 32, lineHeight: 38 }}>You are at {j.from.name}</T><T kind="soft">Arrived at {time(j.times.reachedPickup)}. Help the crew bring the patient on board.</T>
    <Card style={{ gap: 6 }}><T kind="small">Next stop</T><T kind="bold" style={{ fontSize: 20, lineHeight: 26 }}>{j.to.name}, {j.to.gate}</T><T>{j.greenPath ? `Green Path, about ${j.greenMinutes} min` : `Normal route, about ${j.normalMinutes} min`}</T><T>{j.needsReady} of {j.needsTotal} things ready there</T></Card>
    <View style={{ marginTop: 'auto', gap: 8 }}><ErrorText>{error}</ErrorText><Button kind="go" label={busy ? 'Please wait' : 'Patient is on board, start'} disabled={busy} size={19} style={{ minHeight: 68, borderRadius: 20 }} onPress={onLeave} /></View>
  </View>;
}
const CHECKS = ['Patient handed to the hospital team', 'Papers handed over', 'Stretcher back in the ambulance', 'Ambulance cleaned'];
export function HandoverScreen({ job: j, busy, error, onFinish }: { job: DriverJob; busy: boolean; error: string; onFinish(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [done, setDone] = useState<boolean[]>(CHECKS.map(() => false)), left = done.filter(x => !x).length;
  const mins = j.times.arrived && j.times.leftPickup ? Math.max(1, Math.round((Date.parse(j.times.arrived) - Date.parse(j.times.leftPickup)) / 60000)) : 0;
  return <ScrollView style={{ flex: 1, backgroundColor: t.page }} contentContainerStyle={{ flexGrow: 1, padding: 16, paddingTop: inset.top + 24, paddingBottom: inset.bottom + 16, gap: 14 }}>
    <T kind="title" style={{ fontSize: 32, lineHeight: 38 }}>You are at {j.to.name}</T><T kind="soft">{j.to.gate}. {j.waiting ? `${j.waiting} are waiting.` : ''}</T>
    <Row>{([[time(j.times.leftPickup), 'left pickup'], [time(j.times.arrived), 'arrived'], [`${mins} min`, 'on the road']]).map(([v, l]) => <Card key={l} style={{ flex: 1, padding: 12 }}><T style={{ fontFamily: FONT.head, fontSize: 23, lineHeight: 29 }}>{v}</T><T kind="small">{l}</T></Card>)}</Row>
    <T kind="bold" style={{ fontSize: 18 }}>Before you leave</T>
    <Card style={{ paddingVertical: 4 }}>{CHECKS.map((c, i) => <Pressable key={c} accessibilityRole="checkbox" accessibilityState={{ checked: done[i] }} accessibilityLabel={c} onPress={() => setDone(done.map((x, k) => (k === i ? !x : x)))} style={{ minHeight: 64, flexDirection: 'row', alignItems: 'center', gap: 16, borderTopWidth: i ? 1 : 0, borderColor: t.line }}><CheckBox on={done[i]} size={36} /><T kind="bold" style={{ fontSize: 18, flex: 1 }}>{c}</T></Pressable>)}</Card>
    <View style={{ marginTop: 'auto', gap: 8 }}><T kind="small">{left ? `${left} left to tick before you can end the trip.` : 'All done. Ending the trip stops location sharing.'}</T><ErrorText>{error}</ErrorText><Button kind="go" label="End trip and stop sharing" size={18} disabled={busy || left > 0} style={{ minHeight: 64, borderRadius: 20 }} onPress={onFinish} /></View>
  </ScrollView>;
}
export function WaitingScreen({ last, error, onPrefs }: { last: DriverJob | null; error: string; onPrefs(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets();
  return <View style={{ flex: 1 }}><RaahiMap mode="city" bottom={300} top={inset.top} /><View style={{ marginTop: 'auto', backgroundColor: t.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 18, paddingBottom: inset.bottom + 18, gap: 10 }}>
    <Row style={{ gap: 12 }}><View style={{ width: 48, height: 48, borderRadius: 24, backgroundColor: GREEN, alignItems: 'center', justifyContent: 'center' }}><Icon name="check" color="#fff" width={3} /></View><T kind="title" style={{ flex: 1 }}>{last ? 'Trip ended' : 'You are available'}</T></Row>
    <T>{last ? `Finished at ${time(last.times.leaves)}. Location sharing has stopped. ` : ''}New trips appear here by themselves.</T><ErrorText>{error}</ErrorText><Button kind="plain" label="Preferences" onPress={onPrefs} /></View></View>;
}
