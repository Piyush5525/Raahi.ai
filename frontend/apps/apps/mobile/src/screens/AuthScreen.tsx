import { cleanPhone, codeError, errorText, newPasswordError, phoneError, type Session } from '@raahi/shared';
import { GoogleSignin, isSuccessResponse } from '@react-native-google-signin/google-signin';
import { useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { api, GOOGLE_IOS_CLIENT_ID, GOOGLE_WEB_CLIENT_ID } from '../config';
import { Button, ErrorText, Field, Logo, Row, T } from '../components/ui';
import { FONT, useTheme } from '../theme';

type Step = 'in' | 'forgot' | 'code' | 'password';
export function AuthScreen({ onDone }: { onDone(s: Session): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [step, setStep] = useState<Step>('in'), [phone, setPhone] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false), [wait, setWait] = useState(0), reset = useRef('');
  useEffect(() => { if (wait <= 0) return; const h = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(h); }, [wait]);
  const go = (s: Step) => { setStep(s); setError(''); setPassword(''); setCode(''); };
  const run = async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); } };
  const sendCode = () => run(async () => { await api.requestResetCode(cleanPhone(phone)); setWait(30); setStep('code'); });
  const submit = () => {
    const bad = (step === 'in' || step === 'forgot' ? phoneError(phone) : '') || (step === 'in' && !password ? 'Enter your password.' : step === 'password' ? newPasswordError(password) : step === 'code' ? codeError(code) : '');
    if (bad) return setError(bad);
    if (step === 'forgot') return void sendCode();
    void run(async () => {
      if (step === 'in') onDone(await api.signIn(cleanPhone(phone), password));
      if (step === 'code') { reset.current = (await api.verifyResetCode(cleanPhone(phone), code)).resetToken; go('password'); }
      if (step === 'password') onDone(await api.setPassword(reset.current, password));
    });
  };
  const google = async () => {
    if (!GOOGLE_WEB_CLIENT_ID) return setError('Google sign-in is not set up yet. Use your phone number for now.');
    try {
      GoogleSignin.configure({ webClientId: GOOGLE_WEB_CLIENT_ID, iosClientId: GOOGLE_IOS_CLIENT_ID || undefined });
      await GoogleSignin.hasPlayServices();
      const r = await GoogleSignin.signIn(), token = isSuccessResponse(r) ? r.data.idToken : null;
      if (token) await run(async () => onDone(await api.signInWithGoogle(token)));
    } catch { setError('Google sign-in did not finish. Try again, or use your phone number.'); }
  };
  const title = { in: 'Sign in', forgot: 'Reset your password', code: 'Enter the code', password: 'Set a new password' }[step], action = { in: 'Sign in', forgot: 'Send code', code: 'Check code', password: 'Save password' }[step];
  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1, backgroundColor: t.page }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, justifyContent: 'center', padding: 22, paddingTop: inset.top + 22, paddingBottom: inset.bottom + 22, gap: 14 }}>
    <Row><Logo height={64} /><T style={{ fontFamily: FONT.head, fontSize: 34, lineHeight: 42, letterSpacing: 3, color: t.night ? '#5cc5f7' : '#0674b8' }}>RAAHI</T></Row>
    <T kind="title">{title}</T>
    {step === 'in' && <><T>For hospital staff and ambulance drivers.</T><Button kind="outline" label="Continue with Google" onPress={() => void google()} disabled={busy} /><T kind="small" style={{ textAlign: 'center' }}>or use your phone</T></>}
    {step === 'forgot' && <T>We'll text a 6-digit code to your phone.</T>}
    {step === 'code' && <T>Sent to +91 {phone}.</T>}
    {(step === 'in' || step === 'forgot') && <Field label="Phone number" prefix="+91" keyboardType="phone-pad" autoComplete="tel-national" textContentType="telephoneNumber" placeholder="98765 43210" value={phone} onChangeText={setPhone} />}
    {(step === 'in' || step === 'password') && <Field label={step === 'in' ? 'Password' : 'New password'} secret autoComplete={step === 'in' ? 'current-password' : 'new-password'} value={password} onChangeText={setPassword} onSubmitEditing={submit} />}
    {step === 'password' && <T kind="small">At least 8 characters.</T>}
    {step === 'code' && <Field label="6-digit code" keyboardType="number-pad" autoComplete="one-time-code" textContentType="oneTimeCode" maxLength={6} value={code} onChangeText={v => setCode(v.replace(/\D/g, ''))} style={{ fontSize: 26, letterSpacing: 10, textAlign: 'center' }} />}
    <ErrorText>{error}</ErrorText>
    <Button label={busy ? 'Please wait' : action} onPress={submit} disabled={busy} />
    {step === 'in' && <><Button kind="link" label="Forgot password" onPress={() => go('forgot')} /><T kind="small" style={{ textAlign: 'center' }}>Need an account? Your hospital’s administrator creates it for you.</T></>}
    {step === 'code' && <Row style={{ justifyContent: 'space-between' }}><Button kind="link" label={wait > 0 ? `Send again in ${wait} s` : 'Send again'} disabled={wait > 0 || busy} onPress={() => void sendCode()} /><Button kind="link" label="Change number" onPress={() => go('forgot')} /></Row>}
    {step === 'forgot' && <Button kind="link" label="Back to sign in" onPress={() => go('in')} />}
  </ScrollView></KeyboardAvoidingView>;
}
