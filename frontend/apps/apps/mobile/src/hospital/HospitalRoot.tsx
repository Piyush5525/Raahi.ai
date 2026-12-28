import { PRIORITY, running, stage } from '@raahi/shared';
import { useCallback, useEffect, useState } from 'react';
import { BackHandler, Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Banner, useToast } from '../components/parts';
import { Button, Card, Dock, Row, T, Tag } from '../components/ui';
import type { Signed } from '../config';
import { useTheme } from '../theme';
import { useCases } from '../useCases';
import { CaseScreen } from './CaseScreen';
import { SendFlow } from './SendFlow';

type Tab = 'now' | 'send' | 'account';
/** Hospital staff: follow transfers, answer and prepare (receiving), or send a patient (sending). The server decides what each may do. */
export function HospitalRoot({ me, onSignOut }: { me: Signed; onSignOut(): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), sends = me.role === 'sending_hospital', [tab, setTab] = useState<Tab>('now'), [open, setOpen] = useState<string | null>(null), [toast, say] = useToast(inset.bottom + 96), { cases, error, live, replace } = useCases(say), c = cases?.find(x => x.id === open);
  const back = useCallback(() => { if (open) setOpen(null); else if (tab !== 'now') setTab('now'); else return false; return true; }, [open, tab]);
  useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', back); return () => b.remove(); }, [back]);
  const groups = [['Now', (cases ?? []).filter(running)], ['Finished', (cases ?? []).filter(x => !running(x))]] as const;
  return <View style={{ flex: 1, backgroundColor: t.page }}><Banner top={inset.top} text={error ? `${error} Showing the last update.` : cases && !live ? 'Connecting again. News may be late.' : ''} />
    <View style={{ flex: 1 }}>{tab === 'account' ? <View style={{ padding: 20, paddingTop: inset.top + 20, gap: 14 }}><T kind="title">Account</T><Card><T kind="bold">{me.name}</T><T kind="small">{sends ? 'Sending hospital' : 'Receiving hospital'}</T></Card><T kind="small">RAAHI keeps a patient code and an age group. It never keeps a name, phone number, address, ID number or document.</T><Button kind="plain" label="Sign out" onPress={onSignOut} /></View>
      : tab === 'send' ? <SendFlow onDone={x => { replace(x); say(`${x.receiving_hospital?.name} was asked. Patient code ${x.patient_code}.`); setTab('now'); setOpen(x.id); }} />
      : c ? <CaseScreen c={c} role={me.role} onBack={() => setOpen(null)} onChange={replace} say={say} />
      : <ScrollView contentContainerStyle={{ padding: 16, paddingTop: inset.top + 16, gap: 12 }}><T kind="title">{sends ? 'Patients I sent' : 'Patients for us'}</T>
        {!cases && <T>{error || 'Loading'}</T>}{cases?.length === 0 && <Card><T>{sends ? 'No transfers yet. Tap “Send” to ask a hospital.' : 'No hospital has asked you. A new request appears here by itself.'}</T></Card>}
        {groups.map(([name, l]) => l.length > 0 && <View key={name} style={{ gap: 8 }}><T kind="bold">{name}</T>{l.map(x => <Pressable key={x.id} accessibilityRole="button" onPress={() => setOpen(x.id)}><Card><Row style={{ justifyContent: 'space-between' }}><T kind="bold" style={{ flex: 1 }}>{x.patient_code}</T>{x.priority && <Tag text={PRIORITY[x.priority]} tone={x.priority === 'critical' ? 'critical' : x.priority === 'urgent' ? 'warn' : 'good'} />}</Row><T>{stage(x)[0]}</T><T kind="small">{sends ? `To ${x.receiving_hospital?.name}` : `From ${x.sending_hospital?.name}`}{x.eta ? `, about ${Math.round(x.eta.minutes)} min` : ''}</T></Card></Pressable>)}</View>)}</ScrollView>}</View>
    <Dock<Tab> bottom={inset.bottom} value={tab} onChange={v => { setTab(v); setOpen(null); }} items={[['now', 'Transfers', 'list'], ...(sends ? [['send', 'Send', 'plus'] as [Tab, string, 'plus']] : []), ['account', 'Account', 'person']]} />{toast}
  </View>;
}
