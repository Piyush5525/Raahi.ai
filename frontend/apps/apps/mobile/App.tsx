import { Figtree_500Medium, Figtree_700Bold } from '@expo-google-fonts/figtree';
import { Jost_700Bold } from '@expo-google-fonts/jost';
import { ROLE_LABEL } from '@raahi/shared';
import { useFonts } from 'expo-font';
import * as SecureStore from 'expo-secure-store';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useMemo, useState } from 'react';
import { useColorScheme, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { Button, T } from './src/components/ui';
import { server, type Signed } from './src/config';
import { DriverRoot } from './src/driver/DriverRoot';
import { HospitalRoot } from './src/hospital/HospitalRoot';
import { AuthScreen } from './src/screens/AuthScreen';
import type { Prefs } from './src/screens/PrefsScreen';
import { ThemeContext, themeFor, useTheme } from './src/theme';

const DEFAULTS: Prefs = { voice: true, volume: 1, display: 'auto' };
/** One app. The account decides what opens: hospital staff get the hospital side, drivers get the driver side. */
export default function App() {
  const [fonts] = useFonts({ Figtree_500Medium, Figtree_700Bold, Jost_700Bold }), [ready, setReady] = useState(false), [session, setSession] = useState<Signed | null>(null), [prefs, setPrefs] = useState(DEFAULTS), [note, setNote] = useState(''), system = useColorScheme();
  const theme = useMemo(() => themeFor(prefs.display === 'auto' ? system === 'dark' : prefs.display === 'night'), [prefs.display, system]);
  useEffect(() => { void (async () => { try { const [s, p] = await Promise.all([SecureStore.getItemAsync('session'), SecureStore.getItemAsync('prefs')]); if (s) { const v = JSON.parse(s) as Signed; if (v.role in ROLE_LABEL) { server.setToken(v.token); setSession(v); } } if (p) setPrefs({ ...DEFAULTS, ...(JSON.parse(p) as Prefs) }); } catch { /* start fresh */ } setReady(true); })(); }, []);
  const save = (s: Signed | null, why = '') => { server.setToken(s?.token ?? null); setSession(s); setNote(why); void (s ? SecureStore.setItemAsync('session', JSON.stringify(s)) : SecureStore.deleteItemAsync('session')); };
  const change = (p: Partial<Prefs>) => setPrefs(old => { const next = { ...old, ...p }; void SecureStore.setItemAsync('prefs', JSON.stringify(next)); return next; });
  useEffect(() => { server.onExpired = () => save(null, 'Your sign-in has ended. Sign in again.'); return () => { server.onExpired = () => {}; }; });
  if (!fonts || !ready) return null;
  const role = session?.role;
  return <SafeAreaProvider><ThemeContext.Provider value={theme}><StatusBar style={theme.night ? 'light' : 'dark'} />
    {!session ? <AuthScreen onDone={save} note={note} />
      : role === 'sending_hospital' || role === 'receiving_hospital' ? <HospitalRoot me={session} onSignOut={() => save(null)} />
      : role === 'driver' ? <DriverRoot prefs={prefs} change={change} onSignOut={() => save(null)} />
      : <WebOnly onSignOut={() => save(null)} />}
  </ThemeContext.Provider></SafeAreaProvider>;
}
function WebOnly({ onSignOut }: { onSignOut(): void }) { const t = useTheme(); return <View style={{ flex: 1, backgroundColor: t.page, justifyContent: 'center', padding: 24, gap: 14 }}><T kind="title">Use the web dashboard</T><T>The phone app is for drivers and hospital staff. This account works on the web, Windows and Mac.</T><Button label="Sign out" onPress={onSignOut} /></View>; }
