import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, ErrorText, Field, Logo, Row, T } from '../components/ui';
import { useRun } from '../components/parts';
import { API_URL, server, type Signed } from '../config';
import { FONT, useTheme } from '../theme';

/** The same user name and password as on the web. Accounts are made by the owner of the server. */
export function AuthScreen({ onDone, note }: { onDone(s: Signed): void; note: string }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [name, setName] = useState(''), [password, setPassword] = useState(''), { busy, error, setError, run } = useRun();
  const submit = () => { if (!name.trim() || !password) return setError('Enter your user name and password.'); void run(async () => { const s = await server.login(name.trim(), password); onDone({ token: s.token, name: s.username, role: s.role }); }); };
  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1, backgroundColor: t.page }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, justifyContent: 'center', padding: 22, paddingTop: inset.top + 22, paddingBottom: inset.bottom + 22, gap: 14 }}>
    <Row><Logo height={64} /><T style={{ fontFamily: FONT.head, fontSize: 34, lineHeight: 42, letterSpacing: 3, color: t.night ? '#5cc5f7' : '#0674b8' }}>RAAHI</T></Row>
    <T kind="title">Sign in</T><T>For hospital staff and ambulance drivers.</T>{!!note && <T accessibilityRole="alert">{note}</T>}
    <Field label="User name" autoComplete="username" textContentType="username" value={name} onChangeText={setName} /><Field label="Password" secret autoComplete="current-password" textContentType="password" value={password} onChangeText={setPassword} onSubmitEditing={submit} />
    <ErrorText>{error}</ErrorText><Button label={busy ? 'Please wait' : 'Sign in'} onPress={submit} disabled={busy} />
    <T kind="small" style={{ textAlign: 'center' }}>Prototype. Not for real emergencies: call 112. Server: {API_URL.replace(/^https?:\/\//, '')}</T>
  </ScrollView></KeyboardAvoidingView>;
}
