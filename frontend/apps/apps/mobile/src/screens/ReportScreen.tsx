import type { LngLat } from '@raahi/shared';
import { useEffect, useRef, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Tick, useRun } from '../components/parts';
import { RaahiMap } from '../components/RaahiMap';
import { Button, Choices, ErrorText, Field, Sheet, T } from '../components/ui';
import { server } from '../config';
import { whereAmI } from '../location';

const KIND: [string, string][] = [['accident', 'Accident'], ['blockage', 'Road blocked'], ['breakdown', 'Broken-down vehicle'], ['congestion', 'Heavy traffic'], ['other', 'Something else']];
const PASS: [string, string][] = [['open', 'Traffic is moving'], ['partial', 'Some lanes blocked'], ['closed', 'Nothing getting past'], ['unsure', 'Not sure']];
const WAY: [string, string][] = [['N', 'North'], ['E', 'East'], ['S', 'South'], ['W', 'West'], ['unknown', 'Not sure']];
/** A road problem at a place on the map. It stays unconfirmed until an operator decides. */
export function ReportScreen({ at, onDone, onCancel }: { at: LngLat | null; onDone(message: string): void; onCancel(): void }) {
  const inset = useSafeAreaInsets(), [pin, setPin] = useState(at), [kind, setKind] = useState<string | null>(null), [pass, setPass] = useState<string | null>(null), [way, setWay] = useState('unknown'), [roads, setRoads] = useState<string[]>([]), [road, setRoad] = useState<string | null>(null), [note, setNote] = useState(''), [still, setStill] = useState(false), { busy, error, setError, run } = useRun();
  /* The same number for every try, so one report can never count twice. */
  const id = useRef(`phone-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`);
  useEffect(() => { setRoads([]); setRoad(null); if (!pin) return; let over = false; server.roadsAt(pin[1], pin[0], way).then(r => { if (!over) { setRoads(r); if (r.length === 1) setRoad(r[0]); } }).catch(() => {}); return () => { over = true; }; }, [pin?.[0], pin?.[1], way]);
  const here = async () => { const f = await whereAmI(); if (f) setPin(f.position); else setError('Your position is not available. Tap the place on the map.'); };
  const send = () => {
    const bad = !pin ? 'Tap the place on the map first.' : !kind ? 'Choose what happened.' : !pass ? 'Choose if vehicles can pass.' : !still ? 'Stop the ambulance first, or let your partner do this.' : '';
    if (bad) return setError(bad);
    void run(async () => { const r = await server.report({ lat: pin![1], lon: pin![0], type: kind!, passability: pass!, direction: way, ...(road ? { road_id: road } : {}), ...(note.trim() ? { note: note.trim() } : {}), report_id: id.current, stopped_or_passenger: still }); onDone(r.status === 'duplicate' ? 'This was already sent.' : 'Report sent. An operator will check it.'); });
  };
  return <View style={{ flex: 1 }}><RaahiMap mode="city" pin={pin ?? undefined} top={inset.top} bottom={420} onPress={p => { setPin(p); setError(''); }} />
    <Sheet style={{ marginTop: 'auto', maxHeight: '62%', paddingBottom: 4 }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 14, paddingBottom: 10 }}>
      <T kind="title">Report incident</T><T>{pin ? 'Tap the map to move the pin.' : 'Tap the place on the map.'}</T><Button kind="plain" label="Use my position" onPress={() => void here()} />
      <T kind="bold">What happened?</T><Choices items={KIND} value={kind} onChange={setKind} /><T kind="bold">Can vehicles pass?</T><Choices items={PASS} value={pass} onChange={setPass} />
      <T kind="bold">Direction of the blocked traffic</T><Choices items={WAY} value={way} onChange={setWay} />
      {roads.length > 1 ? <><T kind="bold">Which road?</T><Choices items={roads.map(r => [r, r] as [string, string])} value={road} onChange={setRoad} /></> : roads.length === 1 && <T kind="small">On {roads[0]}</T>}
      <Field label="Note. Optional. No names or phone numbers" autoCapitalize="sentences" maxLength={280} value={note} onChangeText={setNote} /><Tick on={still} label="We are stopped, or I am not the one driving" onPress={() => setStill(!still)} />
      <ErrorText>{error}</ErrorText><Button label={busy ? 'Sending' : 'Send the report'} onPress={send} disabled={busy} /><Button kind="link" label="Cancel" onPress={onCancel} />
    </ScrollView></Sheet></View>;
}
