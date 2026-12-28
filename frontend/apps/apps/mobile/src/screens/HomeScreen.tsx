import { inGurugram, junction, JUNCTIONS, searchPlaces, SUGGESTED_PLACES, distanceKm, type LngLat, type Place } from '@raahi/shared';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Choices, ErrorText, Icon, Sheet, T } from '../components/ui';
import { MAPBOX_TOKEN } from '../config';
import { FONT, useTheme } from '../theme';

interface Props { origin: LngLat | null; manualStart: boolean; onManualStart(id: string): void; startId: string; busy: boolean; error: string; onChoose(p: Place): void }
export function HomeScreen({ origin, manualStart, startId, onManualStart, busy, error, onChoose }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets(), [q, setQ] = useState(''), [found, setFound] = useState<Place[]>(SUGGESTED_PLACES), [note, setNote] = useState('');
  useEffect(() => { const stop = new AbortController(), h = setTimeout(() => void searchPlaces(q, MAPBOX_TOKEN, stop.signal).then(r => { if (!stop.signal.aborted) setFound(r); }), q ? 300 : 0); return () => { stop.abort(); clearTimeout(h); }; }, [q]);
  const choose = (p: Place) => { if (!p.inCoverage) return setNote(`${p.name} is outside Gurugram coverage.`); setNote(''); onChoose(p); };
  const tap = (p: LngLat) => { if (!inGurugram(p)) return setNote('Outside Gurugram coverage. Tap a place inside the dashed line.'); const near = [...JUNCTIONS].sort((a, b) => distanceKm(a.position, p) - distanceKm(b.position, p))[0], close = distanceKm(near.position, p) < 0.5; choose({ id: close ? near.id : `pin-${p.join()}`, name: close ? near.name : 'Pinned place', detail: close ? near.detail : `Near ${near.name}`, position: close ? near.position : p, inCoverage: true }); };
  return <View style={{ flex: 1 }}>
    <RaahiMap mode="city" position={origin ?? undefined} top={inset.top + 70} bottom={400} onPress={tap} />
    <View style={{ position: 'absolute', top: inset.top + 8, left: 12, right: 12, backgroundColor: t.bg, borderRadius: 20, elevation: 6, shadowColor: '#04263b', shadowOpacity: 0.25, shadowRadius: 9, shadowOffset: { width: 0, height: 4 } }}><TextInput accessibilityLabel="Search for a place in Gurugram" placeholder="Search in Gurugram" placeholderTextColor={t.soft} value={q} onChangeText={setQ} returnKeyType="search" style={{ minHeight: 56, paddingHorizontal: 18, fontSize: 18, fontFamily: FONT.regular, color: t.ink }} /></View>
    <Sheet style={{ marginTop: 'auto', maxHeight: 420 }}>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 12 }}>
        {manualStart && <View style={{ gap: 8 }}><T kind="bold">Where are you starting?</T><T kind="small">Location is off, so choose the nearest junction.</T><ScrollView horizontal showsHorizontalScrollIndicator={false}><Choices items={['CYB', 'IFF', 'MCC', 'RAJ', 'SUB'].map(id => [id, junction(id).name])} value={startId} onChange={onManualStart} /></ScrollView></View>}
        <T kind="title">Where to?</T>
        <ErrorText>{note || error}</ErrorText>
        {found.map(p => <Pressable key={p.id} disabled={busy} accessibilityRole="button" accessibilityLabel={`${p.name}, ${p.inCoverage ? p.detail : 'outside Gurugram coverage'}`} onPress={() => choose(p)} style={{ flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 58, borderBottomWidth: 1, borderColor: t.line }}><Icon name={p.inCoverage ? 'pin' : 'closed'} color={p.inCoverage ? t.blue : t.soft} /><View style={{ flex: 1 }}><T kind="bold">{p.name}</T><T kind="small">{p.inCoverage ? p.detail : 'Outside Gurugram coverage'}</T></View></Pressable>)}
        {!found.length && <T>No match in Gurugram. Check the spelling, or tap the map.</T>}
        <T kind="small">{busy ? 'Finding routes' : 'RAAHI works inside Gurugram city only.'}</T>
      </ScrollView>
    </Sheet>
  </View>;
}
