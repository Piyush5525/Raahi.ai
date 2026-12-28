import { ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Choices, T } from '../components/ui';
import { useTheme } from '../theme';

export interface Prefs { voice: boolean; volume: number; display: 'auto' | 'day' | 'night' }
export function PrefsScreen({ prefs, onChange, onSignOut, onJourneys }: { prefs: Prefs; onChange(p: Partial<Prefs>): void; onSignOut(): void; onJourneys?(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets();
  return <ScrollView style={{ backgroundColor: t.bg }} contentContainerStyle={{ padding: 20, paddingTop: inset.top + 20, gap: 18 }}>
    <T kind="title">Settings</T>
    <View style={{ gap: 8 }}><T kind="bold">Display</T><Choices items={[['auto', 'Automatic'], ['day', 'Day'], ['night', 'Night']]} value={prefs.display} onChange={display => onChange({ display })} /></View>
    <View style={{ gap: 4 }}><T kind="bold">Your location and privacy</T><T>Your position is sent only while “GPS tracking” is on and RAAHI is open. The ambulance service sees it, and during a job the two hospitals see it too. Nobody sees it when the switch is off.</T></View>
    {onJourneys && <Button kind="plain" label="Test journeys" onPress={onJourneys} />}
    <Button kind="plain" label="Sign out" onPress={onSignOut} />
  </ScrollView>;
}
