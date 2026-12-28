import { HELP, KIT, NEED, PRIORITY, running, stage, STEP, toLine, type LngLat, type Raw, type Route, type StepName } from '@raahi/shared';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, BackHandler, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Banner, ShareCard, Tick, useRun, useToast } from '../components/parts';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Card, Dock, ErrorText, Fact, Row, Sheet, T, Tag } from '../components/ui';
import { server } from '../config';
import { type Prefs, PrefsScreen } from '../screens/PrefsScreen';
import { ReportScreen } from '../screens/ReportScreen';
import { TripProvider } from '../journey';
import { JourneyScreen } from '../screens/JourneyScreen';
import { ShareProvider, useShare } from '../share';
import { useTheme } from '../theme';
import { ago, useCases, type Case } from '../useCases';

type Tab = 'job' | 'report' | 'prefs' | 'journey';
const MOVING: StepName[] = ['accepted', 'started', 'reached_patient', 'patient_on_board', 'on_the_way'];
interface Props { prefs: Prefs; change(p: Partial<Prefs>): void; onSignOut(): void }
export const DriverRoot = (p: Props) => <ShareProvider><TripProvider><Driver {...p} /></TripProvider></ShareProvider>;

/** The one job of this driver, its real place while it is shared, and road reports. */
function Driver({ prefs, change, onSignOut }: Props) {
  const t = useTheme(), inset = useSafeAreaInsets(), [tab, setTab] = useState<Tab>('job'), [toast, say] = useToast(inset.bottom + 96), { cases, error, live, replace } = useCases(say), share = useShare();
  const c = (cases ?? []).find(running), sends = c?.driver_step && MOVING.includes(c.driver_step) ? c.id : null;
  useEffect(() => { if (cases) share.setJob(sends); }, [sends, cases === null, share.setJob]);
  useEffect(() => { if (share.state !== 'on') return; void activateKeepAwakeAsync('share'); return () => { void deactivateKeepAwake('share'); }; }, [share.state]);
  const back = useCallback(() => { if (tab === 'job') return false; setTab(tab === 'journey' ? 'prefs' : 'job'); return true; }, [tab]);
  useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', back); return () => b.remove(); }, [back]);
  const out = () => { const go = () => { void share.stop().finally(onSignOut); }; if (sends) Alert.alert('A job is running', 'If you sign out, nobody sees where you are.', [{ text: 'Stay', style: 'cancel' }, { text: 'Sign out', onPress: go }]); else go(); };
  const at: LngLat | null = share.fix && share.state === 'on' ? [share.fix.lon, share.fix.lat] : null;
  return <View style={{ flex: 1, backgroundColor: t.page }}>
    <Banner top={inset.top} text={error ? `${error} Showing the last update.` : cases && !live ? 'Connecting again. News may be late.' : ''} />
    <View style={{ flex: 1 }}>{tab === 'journey' ? <JourneyScreen onBack={() => setTab('prefs')} /> : tab === 'prefs' ? <PrefsScreen prefs={prefs} onChange={change} onSignOut={out} onJourneys={() => setTab('journey')} /> : tab === 'report' ? <ReportScreen at={at} onDone={m => { say(m); setTab('job'); }} onCancel={() => setTab('job')} /> : c ? <Job key={c.id} c={c} at={at} onChange={replace} say={say} /> : <ScrollView contentContainerStyle={{ padding: 16, paddingTop: inset.top + 16, gap: 14 }}><T kind="title">{cases ? 'No job right now' : 'My job'}</T><Card><T>{cases ? 'A new job appears here by itself.' : error || 'Loading'}</T></Card><ShareCard /></ScrollView>}</View>
    <Dock<Tab> bottom={inset.bottom} value={tab === 'journey' ? 'prefs' : tab} onChange={setTab} items={[['job', 'My job', 'ambulance'], ['report', 'Report incident', 'plus'], ['prefs', 'Settings', 'prefs']]} />{toast}
  </View>;
}
function Job({ c, at, onChange, say }: { c: Case; at: LngLat | null; onChange(c: Case): void; say(t: string): void }) {
  const inset = useSafeAreaInsets(), t = useTheme(), { busy, error, run } = useRun(), { inside } = useShare(), [line, setLine] = useState<LngLat[]>([]), [asking, setAsking] = useState(false), step = c.driver_step, next = c.next_step;
  const pickup = !step || ['accepted', 'started', 'reached_patient'].includes(step), target = pickup ? c.sending_hospital! : c.receiving_hospital!, goal: LngLat = [target.lon, target.lat], driving = !!step && MOVING.includes(step);
  useEffect(() => { let over = false; const ask = () => server.caseRoute(c.id).then(r => { if (!over) setLine(toLine(r.coords)); }).catch(() => { if (!over) setLine([]); }); void ask(); const h = setInterval(() => void ask(), 10000); return () => { over = true; clearInterval(h); }; }, [c.id, step, target.id]);
  const act = (f: () => Promise<Case>, done: string) => void run(async () => { onChange(await f()); say(done); setAsking(false); });
  const seen: LngLat | null = at ?? (c.position ? [c.position.lon, c.position.lat] : null), route = useMemo<Route>(() => ({ id: 'way', via: '', geometry: line.length > 1 ? line : [seen ?? [c.sending_hospital!.lon, c.sending_hospital!.lat], goal], steps: [], distanceKm: 0, etaMinutes: 0, restrictions: [] }), [line, goal[0], goal[1], seen?.[0], seen?.[1]]);
  return <View style={{ flex: 1 }}><RaahiMap mode="route" route={route} hideRoute={line.length < 2} position={seen ?? undefined} vehicle destination={goal} top={inset.top} bottom={420} />
    <Sheet style={{ marginTop: 'auto', maxHeight: '64%', paddingBottom: 4 }}><ScrollView contentContainerStyle={{ gap: 14, paddingBottom: 10 }}>
      <Row style={{ justifyContent: 'space-between' }}><View style={{ flex: 1 }}><T kind="big">{c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} min` : 'Time not known'}</T><T kind="small">{pickup ? 'Pick up at' : 'Drive to'} {target.name}</T></View>{c.priority && <Tag text={PRIORITY[c.priority]} tone={c.priority === 'critical' ? 'critical' : c.priority === 'urgent' ? 'warn' : 'good'} />}</Row>
      {inside === c.receiving_hospital?.id && next === 'reached_hospital' && <T kind="bold">Your phone is inside the grounds of the hospital. Tap the button when you have arrived.</T>}
      <ErrorText>{error}</ErrorText>
      {next ? <Button label={busy ? 'Please wait' : STEP[next].todo} disabled={busy} onPress={() => act(() => server.step(c.id, next), STEP[next].done)} /> : c.status === 'waiting_for_confirmation' && <T kind="bold">Handed over. The hospital must confirm it.</T>}
      <View><Fact label="Now" value={stage(c)[0]} /><Fact label="Patient code" value={c.patient_code ?? ''} /><Fact label="Needs" value={(c.needs ?? []).map(n => (n === 'other' ? c.other_need || 'Other' : NEED[n])).join(', ') || 'Nothing special'} /><Fact label="Hospital entrance" value={c.readiness?.entry_gate ?? 'Not told'} /><Fact label="Your position" value={c.position ? `${c.position.stale ? 'Old, ' : ''}${ago(c.position.age_s)}` : driving ? 'Not shared' : 'Not needed yet'} last /></View>
      <ShareCard /><Kit c={c} busy={busy} onSave={i => act(() => server.equipmentCheck(c.id, i), 'Checked')} />
      {asking ? <Card style={{ gap: 8 }}><T kind="bold">What do you need?</T>{Object.entries(HELP).map(([k, l]) => <Button key={k} kind="plain" label={l} disabled={busy} onPress={() => act(() => server.askHelp(c.id, k as Raw.HelpIn['kind']), 'The ambulance service was asked for help')} />)}<Button kind="link" label="Back" onPress={() => setAsking(false)} /></Card>
        : c.status === 'open' && <Button kind="outline" label={c.help ? (c.help.seen_at ? 'Help is coming. Ask again' : 'Help was asked') : 'I need help'} onPress={() => setAsking(true)} />}
      <T kind="small" color={t.soft}>{line.length > 1 ? 'The line is a preview with assumed speeds. It is not navigation and is not checked for ambulances.' : 'No line is shown: it needs your position.'} Road signs and your judgement come first.</T>
    </ScrollView></Sheet></View>;
}
function Kit({ c, busy, onSave }: { c: Case; busy: boolean; onSave(i: Raw.EquipmentIn['items']): void }) {
  const need = c.equipment_needed ?? [], [on, setOn] = useState<Record<string, boolean>>(() => c.equipment_check?.items ?? {});
  if (!need.length) return null;
  return <Card><T kind="bold">Equipment on board</T><T kind="small">{c.equipment_check ? (c.equipment_check.missing.length ? 'Something is missing' : 'Checked') : 'Please check'}</T>{need.map(n => <Tick key={n.id} on={!!on[n.id]} label={KIT[n.id] ?? n.label.en} onPress={() => setOn({ ...on, [n.id]: !on[n.id] })} />)}<Button kind="plain" label="Save the check" disabled={busy} onPress={() => onSave(Object.fromEntries(need.map(n => [n.id, !!on[n.id]])))} /></Card>;
}
