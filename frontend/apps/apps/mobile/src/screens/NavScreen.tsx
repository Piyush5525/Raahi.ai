import { clock, formatDistance, STATUS_LABEL, type AlertCard, type DriverJob, type TripState } from '@raahi/shared';
import { useState } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Icon, Row, Sheet, StatusChip, T } from '../components/ui';
import { DEEP, FONT, GREEN, useTheme } from '../theme';

interface Props { s: TripState; job: DriverJob; muted: boolean; busy: boolean; onMute(): void; onReport(): void; onArrived(): void; onTake(): void; onKeep(): void }
const label = (a: AlertCard) => a.label ?? (a.status === 'closed' ? 'Verified closure' : a.status === 'uncertain' ? 'Unconfirmed' : STATUS_LABEL[a.status]);
/** The road can be open and still slow. Show that in amber, not green. */
const tone = (a: AlertCard) => (a.status === 'open' && a.label ? 'partial' : a.status);

export function NavScreen({ s, job, muted, busy, onMute, onReport, onArrived, onTake, onKeep }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets(), [topH, setTopH] = useState(120), step = s.nextStep, a = s.alert, paused = s.gps !== 'ok' || !!a?.noRoute, target = job.status === 'accepted' ? job.from : job.to, signal = job.signals[0], showSignal = !!signal && s.online && !paused;
  const head = a?.noRoute ? ['Guidance unavailable', 'No route available within Gurugram.'] : s.gps === 'lost' ? ['GPS signal lost', 'Turns are paused until the signal returns.'] : s.gps === 'outside' ? ['Outside Gurugram coverage', 'Guidance is suspended until you return.'] : null;
  return <View style={{ flex: 1 }}>
    <RaahiMap mode="drive" vehicle route={s.route} position={s.position} heading={s.heading} destination={s.trip.destination.position} alert={a} top={topH} bottom={225 + inset.bottom} />
    <View onLayout={e => setTopH(e.nativeEvent.layout.height + inset.top)} style={{ position: 'absolute', top: inset.top + 8, left: 12, right: 12, gap: 8 }}>
      <View accessible accessibilityLiveRegion="polite" style={{ backgroundColor: DEEP, borderRadius: 20, padding: 14, flexDirection: 'row', alignItems: 'center', gap: 14 }}>
        {head ? <View style={{ flex: 1 }}><T color="#fff" style={{ fontFamily: FONT.head, fontSize: 26, lineHeight: 31 }}>{head[0]}</T><T color="#fff">{head[1]}</T></View>
          : step && <><Icon name={step.maneuver} size={54} color="#fff" /><View style={{ flex: 1 }}><T kind="big" color="#fff">{formatDistance(s.metersToStepKm)}</T><T color="#fff" style={{ fontSize: 18, fontFamily: FONT.bold }}>{step.maneuver === 'arrive' ? `Arrive at ${s.trip.destination.name}` : `${step.maneuver === 'straight' ? 'Continue on' : `Turn ${step.maneuver} onto`} ${step.road} at ${step.place}`}</T></View></>}
      </View>
      {!s.online ? <Card status="uncertain" label="No internet" title="Live alerts unavailable" detail={`Following your saved route. Last synced ${clock(s.lastSync)}.`} />
        : a && <Card status={tone(a)} label={label(a)} title={a.title} detail={a.detail}>
          {a.offer ? <Row><Button style={{ flex: 1 }} label={`Save ${a.offer.savesMinutes} min`} onPress={onTake} /><Button style={{ flex: 1, backgroundColor: t.bg }} kind="plain" label="Keep route" onPress={onKeep} /></Row>
            : null}
        </Card>}
      {showSignal && !a?.offer && <View accessible accessibilityLiveRegion="polite" style={{ backgroundColor: t.status[signal.state === 'green' ? 'open' : 'uncertain'][1], borderRadius: 18, padding: 12, flexDirection: 'row', alignItems: 'center', gap: 12 }}><View style={{ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: signal.state === 'green' ? GREEN : '#1b5290' }}><Icon name={signal.state === 'green' ? 'check' : 'uncertain'} size={22} color="#fff" width={3} /></View><View style={{ flex: 1 }}><T color={t.status[signal.state === 'green' ? 'open' : 'uncertain'][0]} style={{ fontFamily: FONT.head, fontSize: 19, lineHeight: 24 }}>{signal.state === 'green' ? 'Next signal is green' : signal.state === 'asked' ? 'Signal asked to clear' : 'Signal not confirmed'}</T><T kind="small" color={t.ink}>{signal.junction}. Check every junction yourself.</T></View></View>}
    </View>
    <Sheet style={{ marginTop: 'auto', paddingBottom: inset.bottom + 14 }}>
      <Row style={{ alignItems: 'flex-start' }}>{[[paused ? 'Paused' : clock(Date.now() + s.minutesLeft * 60000), 'arrival'], [paused ? '–' : String(s.minutesLeft), 'min left'], [s.kmLeft.toFixed(1), 'km left']].map(([v, l]) => <View key={l} accessible style={{ flex: 1 }}><T style={{ fontFamily: FONT.head, fontSize: 27, lineHeight: 32 }}>{v}</T><T kind="small">{l}</T></View>)}</Row>
      <T kind="small" color={t.ink}><T kind="small" color={t.ink} style={{ fontFamily: FONT.bold }}>{target.name}, {target.gate}.</T> {job.status === 'accepted' ? 'Picking up the patient.' : `${job.needsReady} of ${job.needsTotal} things ready.`}</T>
      <Row><Button kind="plain" icon={muted ? 'mute' : 'speaker'} a11y={muted ? 'Voice is off. Turn on' : 'Mute voice'} onPress={onMute} style={{ minHeight: 60, width: 62 }} /><Button kind="warn" label="Road blocked" size={16} onPress={onReport} style={{ flex: 1, minHeight: 60, paddingHorizontal: 8 }} /><Button label="I have arrived" size={16} disabled={busy} onPress={onArrived} style={{ flex: 1, minHeight: 60, paddingHorizontal: 8 }} /></Row>
    </Sheet>
  </View>;
}
function Card({ status, label, title, detail, children }: { status: AlertCard['status']; label: string; title: string; detail: string; children?: React.ReactNode }) {
  const t = useTheme(), [fg, bg] = t.status[status];
  return <View accessibilityLiveRegion="assertive" style={{ backgroundColor: bg, borderRadius: 18, padding: 14, gap: 4 }}><StatusChip status={status} label={label} /><T color={fg} style={{ fontFamily: FONT.head, fontSize: 23, lineHeight: 28 }}>{title}</T><T style={{ marginBottom: children ? 6 : 0 }}>{detail}</T>{children}</View>;
}
