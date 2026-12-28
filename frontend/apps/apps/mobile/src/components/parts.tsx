import { errorText } from '@raahi/shared';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { Pressable, Switch, View } from 'react-native';
import { DEEP, SOLID, useTheme } from '../theme';
import { useShare, type ShareState } from '../share';
import { ago } from '../useCases';
import { Button, Card, CheckBox, ErrorText, Fact, Row, T } from './ui';

/** Runs one action at a time and keeps what went wrong. */
export function useRun() {
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const run = useCallback(async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); } }, []);
  return { busy, error, setError, run };
}
export function useToast(bottom: number): [ReactNode, (t: string) => void] {
  const [text, setText] = useState('');
  useEffect(() => { if (!text) return; const h = setTimeout(() => setText(''), 5000); return () => clearTimeout(h); }, [text]);
  return [!!text && <View accessibilityLiveRegion="polite" style={{ position: 'absolute', left: 14, right: 14, bottom, backgroundColor: DEEP, borderRadius: 16, padding: 16 }}><T color="#fff">{text}</T></View>, setText];
}
export const Banner = ({ top, text }: { top: number; text: string }) => (text ? <View accessibilityRole="alert" style={{ backgroundColor: '#ffc93c', paddingTop: top + 6, paddingBottom: 8, paddingHorizontal: 16 }}><T color="#1d2147">{text}</T></View> : null);
export const Tick = ({ on, label, onPress }: { on: boolean; label: string; onPress(): void }) => <Pressable accessibilityRole="checkbox" accessibilityState={{ checked: on }} accessibilityLabel={label} onPress={onPress}><Row style={{ minHeight: 48, gap: 12 }}><CheckBox on={on} /><T style={{ flex: 1 }}>{label}</T></Row></Pressable>;

const SAY: Record<ShareState, [string, string]> = {
  off: ['Off', 'Nobody sees where you are. The ambulance service cannot tell how far away you are.'], asking: ['Asking', 'Waiting for this phone to give its position.'],
  on: ['On', 'The ambulance service, and the hospitals of your job, see where you are.'], denied: ['Not allowed', 'RAAHI may not use your location. Tap “Try again” and allow it.'],
  blocked: ['Not allowed', 'RAAHI may not use your location. Allow “Location” for RAAHI in the phone settings.'], nowhere: ['No signal', 'This phone cannot tell where it is. Is location switched on? Your last position is shown to others as old.'],
  failed: ['Not sent', 'The last position did not reach the server. The next one is tried by itself.'],
};
export function ShareCard() {
  const s = useShare(), t = useTheme(), on = s.state !== 'off', [head, text] = SAY[s.state], [, tick] = useState(0);
  useEffect(() => { if (!on) return; const h = setInterval(() => tick(n => n + 1), 5000); return () => clearInterval(h); }, [on]);
  return <Card style={{ gap: 8 }}><Row style={{ justifyContent: 'space-between' }}><View style={{ flex: 1 }}><T kind="bold">GPS tracking</T><T kind="small" accessibilityLiveRegion="polite">{head}</T></View><Switch accessibilityLabel="GPS tracking" value={on} onValueChange={v => (v ? s.start() : void s.stop())} trackColor={{ true: SOLID, false: t.edge }} /></Row>
    <T kind="small">{text}</T>{on && <><Fact label="Last sent" value={s.sentAt ? ago((Date.now() - s.sentAt) / 1000) : 'Nothing yet'} /><Fact label="Accuracy" value={s.fix?.accuracy_m ? `${Math.round(s.fix.accuracy_m)} m` : 'Not known'} last /></>}
    <ErrorText>{s.error}</ErrorText>{(s.state === 'denied' || s.state === 'blocked' || s.state === 'nowhere') && <Button kind="plain" label={s.state === 'blocked' ? 'Open the settings' : 'Try again'} onPress={s.start} />}
    {on && <T kind="small">Keep RAAHI open. Nothing is sent while the app is in the background or the phone is locked.</T>}</Card>;
}
