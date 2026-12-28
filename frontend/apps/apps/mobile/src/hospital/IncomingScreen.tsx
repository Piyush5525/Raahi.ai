import type { Hospital, Transfer } from '@raahi/shared';
import { TRANSFER_LABEL } from '@raahi/shared';
import { Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Card, Icon, Row, Tag, T } from '../components/ui';
import { FONT, SOLID, useTheme } from '../theme';
import { asRoute, call, time, UrgencyTag, who } from './common';

interface Props { hospital: Hospital; list: Transfer[]; current?: Transfer; onChoose(t: Transfer): void; onOpen(t: Transfer): void; onPrepare(): void }
export function IncomingScreen({ hospital, list, current: c, onChoose, onOpen, onPrepare }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets();
  const times: [string | undefined, string, boolean][] = c ? [[c.times.reachedPickup, 'At pickup', true], [c.times.leftPickup, 'Left pickup', true], [c.times.arrived ?? c.times.arrives, c.times.arrived ? 'Arrived' : 'Arrives here', true], [c.times.leaves, 'Leaves, about', false]] : [];
  return <View style={{ flex: 1 }}>
    <View style={{ height: '43%' }}>
      <RaahiMap mode={c ? 'route' : 'city'} vehicle route={c && asRoute(c)} position={c?.position ?? undefined} destination={hospital.position} top={inset.top + 80} bottom={40} />
      <Card style={{ position: 'absolute', top: inset.top + 10, left: 14, right: 14 }}><T kind="title" style={{ fontSize: 21, lineHeight: 26 }}>{hospital.name}</T><T kind="small">{list.length ? `${list.length} ambulance${list.length > 1 ? 's' : ''} on the way` : 'No ambulances on the way'}</T></Card>
    </View>
    <ScrollView style={{ flex: 1, marginTop: -26, backgroundColor: t.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28 }} contentContainerStyle={{ padding: 16, gap: 12 }}>
      {!c && <><T kind="title">Nothing incoming</T><T>When a hospital or clinic sends you a patient, the ambulance appears here.</T></>}
      {c && <>
        <Row style={{ justifyContent: 'space-between', alignItems: 'flex-end' }}><View accessible style={{ flex: 1 }}><T style={{ fontFamily: FONT.head, fontSize: 44, lineHeight: 48 }}>{c.status === 'arrived' ? 'Here now' : `${c.minutesLeft} min`}</T><T kind="soft">{c.ambulance?.name}, {c.kmLeft.toFixed(1)} km away</T></View><Tag text={c.status === 'on_way' && c.greenPath ? 'Green Path active' : TRANSFER_LABEL[c.status]} tone={c.greenPath ? 'good' : 'plain'} /></Row>
        <Row style={{ alignItems: 'flex-start', gap: 6 }}>{times.map(([v, l, solid], i) => <View key={l} accessible style={{ flex: 1, borderTopWidth: 5, borderStyle: solid ? 'solid' : 'dashed', borderColor: i === 2 ? t.path : v && i < 2 ? SOLID : t.edge, paddingTop: 6 }}><T kind="bold" color={i === 2 ? t.status.open[0] : undefined}>{time(v)}</T><T kind="small" style={{ fontSize: 13, lineHeight: 16 }}>{l}</T></View>)}</Row>
        <Pressable accessibilityRole="button" accessibilityLabel={`Open ${who(c)}`} onPress={() => onOpen(c)} style={{ backgroundColor: c.patient.urgency === 'critical' ? t.status.closed[1] : t.fill, borderRadius: 18, padding: 14, flexDirection: 'row', alignItems: 'center', gap: 10 }}><View style={{ flex: 1 }}><T kind="bold">{who(c)}</T><T kind="small" color={t.ink}>{c.patient.problem}, from {c.from.name}</T></View><UrgencyTag u={c.patient.urgency} /><Icon name="next" size={20} color={t.ink} /></Pressable>
        <Row><Button style={{ flex: 1 }} label={`Prepare, ${c.needs.filter(n => n.ready).length} of ${c.needs.length} ready`} onPress={onPrepare} /><Button kind="plain" label="Call driver" size={16} onPress={() => call(c.ambulance?.phone ?? '', c.ambulance?.driver ?? 'the driver')} /></Row>
        {list.filter(x => x.id !== c.id).map(x => <Pressable key={x.id} accessibilityRole="button" onPress={() => onChoose(x)} style={{ flexDirection: 'row', alignItems: 'center', minHeight: 60, borderTopWidth: 1, borderColor: t.line, paddingTop: 10 }}><View style={{ flex: 1 }}><T kind="bold">{x.ambulance?.name}</T><T kind="small">{x.patient.name}, {TRANSFER_LABEL[x.status].toLowerCase()}</T></View><T style={{ fontFamily: FONT.head, fontSize: 21, lineHeight: 26 }}>{x.minutesLeft} min</T></Pressable>)}
      </>}
    </ScrollView>
  </View>;
}
