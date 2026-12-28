import Slider from '@react-native-community/slider';
import { ScrollView, Switch, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Choices, Row, T } from '../components/ui';
import { SOLID, useTheme } from '../theme';

export interface Prefs { voice: boolean; volume: number; display: 'auto' | 'day' | 'night' }
export function PrefsScreen({ prefs, onChange, onSignOut }: { prefs: Prefs; onChange(p: Partial<Prefs>): void; onSignOut(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets();
  return <ScrollView style={{ backgroundColor: t.bg }} contentContainerStyle={{ padding: 20, paddingTop: inset.top + 20, gap: 18 }}>
    <T kind="title">Preferences</T>
    <Row style={{ justifyContent: 'space-between' }}><View><T kind="bold">Voice guidance</T><T kind="small">English</T></View><Switch accessibilityLabel="Voice guidance" value={prefs.voice} onValueChange={voice => onChange({ voice })} trackColor={{ true: SOLID }} /></Row>
    <View><T kind="bold">Voice volume</T><Slider accessibilityLabel="Voice volume" style={{ height: 48 }} minimumValue={0.1} maximumValue={1} step={0.1} value={prefs.volume} onSlidingComplete={volume => onChange({ volume })} minimumTrackTintColor={t.blue} thumbTintColor={t.blue} /></View>
    <View style={{ gap: 8 }}><T kind="bold">Display</T><Choices items={[['auto', 'Automatic'], ['day', 'Day'], ['night', 'Night']]} value={prefs.display} onChange={display => onChange({ display })} /></View>
    <View style={{ gap: 4 }}><T kind="bold">Your location and privacy</T><T>During a trip, both hospitals see your ambulance on the map, and RAAHI uses your location to guide you and warn you about the road. Sharing stops when you end the trip.</T></View>
    <Button kind="plain" label="Sign out" onPress={onSignOut} />
  </ScrollView>;
}
