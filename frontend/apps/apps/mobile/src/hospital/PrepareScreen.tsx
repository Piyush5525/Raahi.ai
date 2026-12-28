import { errorText, GROUP_LABEL, type Need, type NeedGroup, type Transfer } from '@raahi/shared';
import { useState } from 'react';
import { Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Card, CheckBox, Choices, ErrorText, Header, Row, T } from '../components/ui';
import { care } from '../config';
import { useTheme } from '../theme';

export function PrepareScreen({ transfer: c, others, onChoose, onChange }: { transfer?: Transfer; others: Transfer[]; onChoose(t: Transfer): void; onChange(t: Transfer): void }) {
  const t = useTheme(), inset = useSafeAreaInsets(), [error, setError] = useState('');
  if (!c) return <View style={{ paddingTop: inset.top + 20 }}><Header title="Prepare" /><Card style={{ margin: 14 }}><T>No one is on the way. The list appears when a hospital sends you a patient.</T></Card></View>;
  const ready = c.needs.filter(n => n.ready).length;
  const flip = async (n: Need) => { onChange({ ...c, needs: c.needs.map(x => (x.id === n.id ? { ...x, ready: !x.ready } : x)) }); setError(''); try { onChange(await care.setReady(c.id, n.id, !n.ready)); } catch (e) { onChange(c); setError(errorText(e)); } };
  return <ScrollView contentContainerStyle={{ paddingTop: inset.top + 18, paddingBottom: 12, gap: 10 }}>
    <Header title={`Prepare for ${c.patient.name}`} sub={`${c.ambulance?.name} ${c.status === 'arrived' ? 'is here' : `arrives in ${c.minutesLeft} min`}`} />
    {others.length > 1 && <View style={{ paddingHorizontal: 14 }}><Choices items={others.map(x => [x.id, x.patient.name] as [string, string])} value={c.id} onChange={id => { const x = others.find(o => o.id === id); if (x) onChoose(x); }} /></View>}
    <View style={{ paddingHorizontal: 16, gap: 8 }}><Row style={{ justifyContent: 'space-between' }}><T kind="title" style={{ fontSize: 21, lineHeight: 26 }}>{ready} of {c.needs.length} ready</T><T kind="small">Asked for by {c.from.name}</T></Row><View style={{ height: 12, borderRadius: 6, backgroundColor: t.line, overflow: 'hidden' }}><View style={{ height: 12, borderRadius: 6, width: `${(ready / Math.max(1, c.needs.length)) * 100}%`, backgroundColor: t.path }} /></View><T kind="small">The driver sees how many are ready.</T><ErrorText>{error}</ErrorText></View>
    {(Object.keys(GROUP_LABEL) as NeedGroup[]).map(g => { const list = c.needs.filter(n => n.group === g); return list.length > 0 && <Card key={g} style={{ marginHorizontal: 14, paddingVertical: 10 }}><T kind="small" style={{ fontWeight: '700' }}>{GROUP_LABEL[g]}</T>{list.map(n => <Pressable key={n.id} accessibilityRole="checkbox" accessibilityState={{ checked: n.ready }} accessibilityLabel={n.label} onPress={() => void flip(n)} style={{ minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 14, borderTopWidth: 1, borderColor: t.line }}><CheckBox on={n.ready} /><View style={{ flex: 1 }}><T kind="bold" style={{ fontSize: 16 }}>{n.label}</T>{!!n.note && <T kind="small">{n.note}</T>}</View><T kind="small" color={t.status[n.ready ? 'open' : 'partial'][0]} style={{ fontWeight: '700' }}>{n.ready ? 'Ready' : 'Waiting'}</T></Pressable>)}</Card>; })}
  </ScrollView>;
}
