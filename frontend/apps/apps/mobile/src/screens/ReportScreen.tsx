import { edgeLine, EDGES, errorText, inGurugram, junction, locateOnLine, PASS_LABEL, REPORT_LABEL, type LngLat, type Passability, type ReportKind } from '@raahi/shared';
import { useMemo, useRef, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Choices, ErrorText, Sheet, T } from '../components/ui';
import { api } from '../config';

const COMPASS = ['Northbound', 'Eastbound', 'Southbound', 'Westbound'];
/** Reached only after the driver confirms they are stopped or a passenger. */
export function ReportScreen({ at, onDone, onCancel }: { at: LngLat; onDone(message: string): void; onCancel(): void }) {
  const inset = useSafeAreaInsets(), [pin, setPin] = useState(at), [towards, setTowards] = useState<string | null>(null), [kind, setKind] = useState<ReportKind | null>(null), [pass, setPass] = useState<Passability | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  /* The same id is sent again on a retry, so one report can never count twice. */
  const id = useRef(`${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`);
  const near = useMemo(() => EDGES.map(e => ({ e, off: locateOnLine(edgeLine(e.id), pin).offKm })).filter(x => x.off < 0.3).sort((a, b) => a.off - b.off).slice(0, 2).map(x => x.e), [pin]);
  const options: [string, string][] = [...(near.length ? near.map(e => [e.id, `Towards ${junction(e.to).name}`] as [string, string]) : COMPASS.map(c => [c, c] as [string, string])), ['unsure', 'Unsure']];
  const send = async () => {
    const bad = !towards ? 'Choose the affected direction. You can pick Unsure.' : !kind ? 'Choose what happened. You can pick Unsure.' : !pass ? 'Choose whether vehicles can get past. You can pick Unsure.' : '';
    if (bad || !kind || !pass || !towards) return setError(bad);
    setBusy(true); setError('');
    try { const e = near.find(x => x.id === towards), r = await api.submitReport({ requestId: id.current, position: pin, edgeId: e?.id, towards: e ? junction(e.to).name : towards, kind, passability: pass, observedAt: new Date().toISOString() }); onDone(r.merged ? `Report sent. Added to ${r.incidentId}, awaiting review.` : `Report sent. ${r.incidentId} is awaiting review.`); }
    catch (x) { setError(errorText(x)); setBusy(false); }
  };
  return <View style={{ flex: 1 }}>
    <RaahiMap mode="city" pin={pin} top={inset.top} bottom={560} onPress={p => { if (!inGurugram(p)) return setError('Outside Gurugram coverage.'); setPin(p); setTowards(null); }} />
    <Sheet style={{ marginTop: 'auto', maxHeight: '72%', paddingBottom: inset.bottom + 14 }}><ScrollView contentContainerStyle={{ gap: 14 }}>
      <T kind="title">Report an incident</T><T>{near.length ? `Near ${near[0].road}, between ${junction(near[0].from).name} and ${junction(near[0].to).name}.` : 'At the pin on the map.'} Tap the map to move the pin.</T>
      <T kind="bold">Which direction is affected?</T><Choices items={options} value={towards} onChange={setTowards} />
      <T kind="bold">What happened?</T><Choices<ReportKind> items={Object.entries(REPORT_LABEL) as [ReportKind, string][]} value={kind} onChange={setKind} />
      <T kind="bold">Can vehicles get past?</T><Choices<Passability> items={Object.entries(PASS_LABEL) as [Passability, string][]} value={pass} onChange={setPass} />
      <ErrorText>{error}</ErrorText><Button label={busy ? 'Sending' : 'Send report'} onPress={() => void send()} disabled={busy} /><Button kind="link" label="Cancel" onPress={onCancel} />
    </ScrollView></Sheet>
  </View>;
}
