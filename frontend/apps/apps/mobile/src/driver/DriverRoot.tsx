import { errorText, TripSession, type DriverJob, type DriverStep, type Hospital, type TripState } from '@raahi/shared';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, BackHandler, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, T } from '../components/ui';
import { api, care } from '../config';
import { askForLocation, watchPosition, whereAmI } from '../location';
import { NavScreen } from '../screens/NavScreen';
import { type Prefs, PrefsScreen } from '../screens/PrefsScreen';
import { ReportScreen } from '../screens/ReportScreen';
import { DEEP, useTheme } from '../theme';
import { HandoverScreen, PickupScreen, RequestScreen, WaitingScreen } from './JobScreens';

const place = (h: Hospital) => ({ id: h.id, name: h.name, detail: h.area, position: h.position, inCoverage: true });
/** One ambulance trip: accept, drive to pickup, drive to the hospital, hand over. Closures reroute the driver on both legs. */
export function DriverRoot({ prefs, change, onSignOut }: { prefs: Prefs; change(p: Partial<Prefs>): void; onSignOut(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [job, setJob] = useState<DriverJob | null>(null), [last, setLast] = useState<DriverJob | null>(null), [live, setLive] = useState<TripState | null>(null), [extra, setExtra] = useState<'none' | 'prefs' | 'report'>('none');
  const [error, setError] = useState(''), [busy, setBusy] = useState(false), [toast, setToast] = useState(''), run = useRef<{ session: TripSession; stop(): void } | null>(null), voice = useRef(prefs), jobRef = useRef<DriverJob | null>(null), starting = useRef(false);
  voice.current = prefs; jobRef.current = job;
  useEffect(() => { if (!toast) return; const h = setTimeout(() => setToast(''), 5000); return () => clearTimeout(h); }, [toast]);
  const load = useCallback(async () => { try { const j = await care.currentJob(); setJob(j); if (j) setLast(null); setError(''); } catch (e) { setError(errorText(e)); } }, []);
  useEffect(() => { void load(); const h = setInterval(() => void load(), 4000); return () => clearInterval(h); }, [load]);

  const stopLeg = useCallback(() => { const r = run.current; run.current = null; if (r) { r.stop(); void r.session.end(); } void Speech.stop(); void deactivateKeepAwake(); setLive(null); }, []);
  useEffect(() => stopLeg, [stopLeg]);
  /** Starts guidance for the current leg. The road alerts come from the same trip service as before. */
  const startLeg = useCallback(async (j: DriverJob) => {
    if (starting.current || run.current) return;
    starting.current = true; setError('');
    try {
      if (!(await askForLocation())) return setError('Location is off. Allow it in your phone settings so the hospitals can see you.');
      const target = j.status === 'accepted' ? j.from : j.to, from = (await whereAmI())?.position;
      if (!from) return setError('We could not get your location. Move to open sky and try again.');
      const trip = await api.createTrip(from, place(target));
      if (!trip.routeAvailable) return setError(`No route available within Gurugram to ${target.name}. Call the control room.`);
      const session = new TripSession(api, trip, { speak: x => { if (voice.current.voice) { void Speech.stop(); Speech.speak(x, { language: 'en-IN', volume: voice.current.volume }); } }, onChange: setLive });
      const onFix = (f: Parameters<TripSession['onLocation']>[0]) => { session.onLocation(f); void care.sendJobLocation(j.id, f).catch(() => {}); };
      const stopGps = await watchPosition(onFix), check = setInterval(() => session.checkGps(), 3000);
      run.current = { session, stop: () => { stopGps(); clearInterval(check); } };
      void activateKeepAwakeAsync(); setLive(session.state); session.start();
    } catch (e) { setError(errorText(e)); } finally { starting.current = false; }
  }, []);
  /* If the app was closed during a trip, pick it up again. */
  useEffect(() => { if (job && (job.status === 'accepted' || job.status === 'on_way') && !run.current && !error) void startLeg(job); }, [job, error, startLeg]);

  const move = async (step: DriverStep, green?: boolean) => {
    const j = jobRef.current; if (!j) return;
    setBusy(true); setError('');
    try { const n = await care.updateJob(j.id, step, green); if (step === 'at_pickup' || step === 'arrived') stopLeg(); if (step === 'done') { setLast(n); setJob(null); } else setJob(n); } catch (e) { setError(errorText(e)); setToast(errorText(e)); } finally { setBusy(false); }
  };
  const back = useCallback(() => { if (extra !== 'none') { setExtra('none'); return true; } return !!jobRef.current; }, [extra]);
  useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', back); return () => b.remove(); }, [back]);
  const report = () => Alert.alert('Is the ambulance moving?', 'Report only when stopped, or ask the paramedic to do it.', [{ text: 'It is moving', style: 'cancel' }, { text: 'Stopped, or I am the paramedic', onPress: () => setExtra('report') }]);

  const driving = !!job && (job.status === 'accepted' || job.status === 'on_way');
  let body;
  if (extra === 'prefs') body = <View style={{ flex: 1, backgroundColor: t.bg }}><View style={{ flex: 1 }}><PrefsScreen prefs={prefs} onChange={change} onSignOut={() => { if (jobRef.current && jobRef.current.status !== 'requested') return Alert.alert('Finish the trip first', 'You can sign out after you end this trip.'); onSignOut(); }} /></View><Button kind="plain" label="Close" style={{ margin: 16, marginBottom: inset.bottom + 16 }} onPress={() => setExtra('none')} /></View>;
  else if (extra === 'report') body = <ReportScreen at={live?.position ?? job?.ambulance.position ?? [77.058, 28.45]} onCancel={() => setExtra('none')} onDone={m => { setToast(m); setExtra('none'); }} />;
  else if (!job) body = <WaitingScreen last={last} error={error} onPrefs={() => setExtra('prefs')} />;
  else if (job.status === 'requested') body = <RequestScreen job={job} busy={busy} error={error} onAccept={g => void move('accept', g)} />;
  else if (job.status === 'at_pickup') body = <PickupScreen job={job} busy={busy} error={error} onLeave={() => void move('left_pickup')} />;
  else if (job.status === 'arrived') body = <HandoverScreen job={job} busy={busy} error={error} onFinish={() => void move('done')} />;
  else if (live) body = <NavScreen s={live} job={job} muted={!prefs.voice} busy={busy} onMute={() => { change({ voice: !prefs.voice }); void Speech.stop(); }} onReport={report} onArrived={() => void move(job.status === 'accepted' ? 'at_pickup' : 'arrived')} onTake={() => void run.current?.session.takeOffer().catch(e => setToast(errorText(e)))} onKeep={() => run.current?.session.dismissAlert()} />;
  else body = <View style={{ flex: 1, backgroundColor: t.page, justifyContent: 'center', padding: 24, gap: 14 }}><T kind="title">{error ? 'Guidance has not started' : 'Starting guidance'}</T><T>{error || 'Finding the best route.'}</T>{!!error && <Button label="Try again" onPress={() => { setError(''); void startLeg(job); }} />}</View>;
  return <View style={{ flex: 1 }}>{body}
    {!!toast && <View accessibilityLiveRegion="polite" style={{ position: 'absolute', left: 14, right: 14, bottom: (driving ? 230 : 110) + inset.bottom, backgroundColor: DEEP, borderRadius: 16, padding: 16 }}><T color="#fff">{toast}</T></View>}
  </View>;
}
