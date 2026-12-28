import { type LngLat, type Trip } from '@raahi/shared';
import { Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Button, ErrorText, Row, Sheet, StatusChip, T } from '../components/ui';
import { FONT, useTheme } from '../theme';

interface Props { trip: Trip; from: string; origin: LngLat; guided: boolean; error: string; onPick(id: string): void; onStart(): void; onBack(): void }
export function PreviewScreen({ trip, from, origin, guided, error, onPick, onStart, onBack }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets(), active = trip.routes.find(r => r.id === trip.activeRouteId), best = Math.min(...trip.routes.map(r => r.etaMinutes));
  if (!active) return <View style={{ flex: 1 }}><RaahiMap mode="city" destination={trip.destination.position} bottom={260} /><Sheet style={{ marginTop: 'auto', paddingBottom: inset.bottom + 18 }}><T kind="title">No route available within Gurugram</T><T>Closed roads block every legal route to {trip.destination.name}.</T><Button label="Choose another destination" onPress={onBack} /></Sheet></View>;
  return <View style={{ flex: 1 }}>
    <RaahiMap mode="route" route={active} others={trip.routes.filter(r => r !== active)} position={origin} destination={trip.destination.position} top={inset.top} bottom={440} />
    <Sheet style={{ marginTop: 'auto', maxHeight: '62%', paddingBottom: inset.bottom + 14 }}>
      <View><T kind="title">{trip.destination.name}</T><T kind="soft">From {from}</T></View>
      <ScrollView contentContainerStyle={{ gap: 10 }}>
        {trip.routes.map(r => <Pressable key={r.id} accessibilityRole="radio" accessibilityState={{ checked: r === active }} onPress={() => onPick(r.id)} style={{ borderWidth: 2, borderColor: r === active ? t.blue : t.line, backgroundColor: r === active ? t.fill : t.bg, borderRadius: 16, padding: 14, gap: 6 }}>
          <Row style={{ justifyContent: 'space-between' }}><T style={{ fontFamily: FONT.head, fontSize: 21, lineHeight: 27 }}>{r.etaMinutes} min</T><T kind="bold">{r.distanceKm.toFixed(1)} km</T></Row>
          <T>Via {r.via}{r.etaMinutes > best ? `, ${r.etaMinutes - best} min slower` : ''}</T>
          {r.restrictions.length ? r.restrictions.map(x => <Row key={x.incidentId} style={{ flexWrap: 'wrap' }}><StatusChip status={x.status} label={x.status === 'open' && x.delayMinutes >= 3 ? 'Heavy traffic' : undefined} /><T kind="small">{x.junction}, {x.direction.toLowerCase()}</T></Row>) : <T kind="small">No restrictions reported</T>}
        </Pressable>)}
        {!guided && <View style={{ gap: 4 }}><T kind="small">Live guidance needs your location. These are the steps for this route:</T>{active.steps.map((s, i) => <T key={i}>{i + 1}. {s.maneuver === 'arrive' ? `Arrive at ${s.place}` : `${s.road} from ${s.place}`}</T>)}</View>}
      </ScrollView>
      <ErrorText>{error}</ErrorText>
      <Button label={guided ? 'Start navigation' : 'Turn on location'} onPress={onStart} /><Button kind="link" label="Change destination" onPress={onBack} />
    </Sheet>
  </View>;
}
