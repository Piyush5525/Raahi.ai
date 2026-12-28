import { errorText, type Hospital, type Transfer } from '@raahi/shared';
import { useCallback, useEffect, useState } from 'react';
import { BackHandler, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Dock, T } from '../components/ui';
import { care } from '../config';
import { DEEP, useTheme } from '../theme';
import { CaseScreen } from './CaseScreen';
import { IncomingScreen } from './IncomingScreen';
import { PatientsScreen } from './PatientsScreen';
import { PrepareScreen } from './PrepareScreen';
import { SendFlow } from './SendFlow';

type Tab = 'incoming' | 'prepare' | 'patients';
type View_ = { kind: 'tabs' } | { kind: 'case'; id: string } | { kind: 'send'; id?: string };

/** Everything hospital and clinic staff can do: receive patients, prepare for them, and send patients out. */
export function HospitalRoot({ onSignOut }: { onSignOut(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [tab, setTab] = useState<Tab>('incoming'), [view, setView] = useState<View_>({ kind: 'tabs' });
  const [me, setMe] = useState<{ hospital: Hospital; staffName: string } | null>(null), [incoming, setIncoming] = useState<Transfer[] | null>(null), [outgoing, setOutgoing] = useState<Transfer[]>([]), [chosen, setChosen] = useState(''), [error, setError] = useState(''), [toast, setToast] = useState('');
  const load = useCallback(async () => { try { const [m, l] = await Promise.all([care.me(), care.listTransfers()]); setMe(m); setIncoming(l.incoming); setOutgoing(l.outgoing); setError(''); } catch (e) { setError(errorText(e)); } }, []);
  useEffect(() => { void load(); const h = setInterval(() => void load(), 5000); return () => clearInterval(h); }, [load]);
  useEffect(() => { if (!toast) return; const h = setTimeout(() => setToast(''), 4500); return () => clearTimeout(h); }, [toast]);
  const back = useCallback(() => { if (view.kind !== 'tabs') setView({ kind: 'tabs' }); else if (tab !== 'incoming') setTab('incoming'); else return false; return true; }, [view, tab]);
  useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', back); return () => b.remove(); }, [back]);

  const all = [...(incoming ?? []), ...outgoing], current = incoming?.find(x => x.id === chosen) ?? incoming?.[0], open = view.kind === 'case' ? all.find(x => x.id === view.id) : undefined;
  const replace = (x: Transfer) => { const f = (l: Transfer[]) => l.map(y => (y.id === x.id ? x : y)); setIncoming(l => l && f(l)); setOutgoing(l => (l.some(y => y.id === x.id) || x.from.id !== me?.hospital.id ? f(l) : [...l, x])); };
  const show = (x: Transfer) => setView(x.status === 'draft' ? { kind: 'send', id: x.id } : { kind: 'case', id: x.id });
  if (!me || !incoming) return <View style={{ flex: 1, backgroundColor: t.page, alignItems: 'center', justifyContent: 'center', padding: 24 }}><T>{error || 'Loading your hospital'}</T></View>;
  if (view.kind === 'send') return <SendFlow from={me.hospital} draft={outgoing.find(x => x.id === view.id)} onChange={replace} onClose={sent => { setView({ kind: 'tabs' }); setTab('patients'); if (sent) setToast(`Sent to ${sent.to?.name}. ${sent.ambulance?.driver} is coming.`); void load(); }} />;
  return <View style={{ flex: 1, backgroundColor: t.page }}>
    {!!error && <View accessibilityRole="alert" style={{ backgroundColor: '#ffc93c', paddingTop: inset.top + 6, paddingBottom: 8, paddingHorizontal: 16 }}><T color="#1d2147">{error} Showing the last update.</T></View>}
    <View style={{ flex: 1 }}>
      {open ? <CaseScreen transfer={open} mine={open.from.id === me.hospital.id} onBack={() => setView({ kind: 'tabs' })} onToast={setToast} />
        : tab === 'incoming' ? <IncomingScreen hospital={me.hospital} list={incoming} current={current} onChoose={x => setChosen(x.id)} onOpen={show} onPrepare={() => setTab('prepare')} />
        : tab === 'prepare' ? <PrepareScreen transfer={current} others={incoming} onChoose={x => setChosen(x.id)} onChange={replace} />
        : <PatientsScreen me={me} incoming={incoming} outgoing={outgoing} onOpen={show} onAdd={() => setView({ kind: 'send' })} onSignOut={onSignOut} />}
    </View>
    <Dock<Tab> bottom={inset.bottom} value={open ? 'patients' : tab} onChange={v => { setView({ kind: 'tabs' }); setTab(v); }} items={[['incoming', 'Incoming', 'pin'], ['prepare', 'Prepare', 'list'], ['patients', 'Patients', 'person']]} />
    {!!toast && <View accessibilityLiveRegion="polite" style={{ position: 'absolute', left: 14, right: 14, bottom: inset.bottom + 92, backgroundColor: DEEP, borderWidth: 1, borderColor: '#ffffff40', borderRadius: 16, padding: 16 }}><T color="#fff">{toast}</T></View>}
  </View>;
}
