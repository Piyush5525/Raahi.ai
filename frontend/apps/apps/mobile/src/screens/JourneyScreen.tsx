import type { HospitalPlace, JourneyReport } from '@raahi/shared';
import { useCallback, useEffect, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Tick, useRun } from '../components/parts';
import { Button, Card, Choices, ErrorText, Fact, Header, Row, T, Tag } from '../components/ui';
import { server } from '../config';
import { useTrip } from '../journey';
import { ago } from '../useCases';

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`, min = (s: number) => `${Math.max(1, Math.round(s / 60))} min`;
/** Ordinary drives without a patient, to see how good the estimated times are. */
export function JourneyScreen({ onBack }: { onBack(): void }) {
  const inset = useSafeAreaInsets(), { on, last, bad, start, end } = useTrip(), { busy, error, setError, run } = useRun(), [places, setPlaces] = useState<HospitalPlace[]>([]), [report, setReport] = useState<JourneyReport | null>(null), [to, setTo] = useState<string | null>(null), [ok, setOk] = useState(false), [, tick] = useState(0);
  const again = useCallback(async () => { const [h, r] = await Promise.all([server.hospitals(), server.journeys()]); setPlaces(h); setReport(r); }, []);
  useEffect(() => { void run(again); }, [again, run]);
  useEffect(() => { if (!on) return; const h = setInterval(() => tick(n => n + 1), 1000); return () => clearInterval(h); }, [!on]);
  const go = () => { if (!to) return setError('Choose the destination.'); if (!ok) return setError('Confirm that this is a drive without a patient.'); void run(async () => { await start(to, places.find(h => h.hospital_id === to)?.name ?? to); setOk(false); }); };
  const stop = (finished: boolean) => void run(async () => { await end(finished); await again(); });
  const lost = on && (Date.now() - on.lastAt) / 1000 > on.gapS;
  return <ScrollView contentContainerStyle={{ padding: 16, paddingTop: inset.top + 12, gap: 14 }}><Header title="Test journeys" sub="Never with a patient" onBack={onBack} />
    <T>Compare the estimated and the actual time of an ordinary drive. A passenger holds the phone, never the person who drives.</T><ErrorText>{error}</ErrorText>
    {on ? <Card style={{ gap: 8 }}><Row style={{ justifyContent: 'space-between' }}><View style={{ flex: 1 }}><T kind="big">{clock((Date.now() - on.startedAt) / 1000)}</T><T kind="small">to {on.destination}</T></View><Tag text={on.reachedAt ? 'Destination reached' : lost ? 'GPS signal lost' : 'GPS active'} tone={lost && !on.reachedAt ? 'warn' : 'good'} /></Row>
      <Fact label="RAAHI ETA at departure" value={min(on.etaS)} /><Fact label="Positions" value={String(on.fixes)} /><Fact label="Last position" value={on.fixes ? ago((Date.now() - on.lastAt) / 1000) : 'None yet'} /><Fact label="Mean accuracy" value={on.accuracyN ? `${Math.round(on.accuracySum / on.accuracyN)} m` : 'Not known'} /><Fact label="GPS gaps" value={String(on.gaps)} /><Fact label="Off the route" value={on.deviation === null ? 'Not known' : `up to ${Math.round(on.deviation)} m`} last />
      <ErrorText>{bad}</ErrorText><T kind="small">Keep RAAHI open and the screen on.</T><Button label="End journey" disabled={busy} onPress={() => stop(true)} /><Button kind="plain" label="Stop, do not compare" disabled={busy} onPress={() => stop(false)} /></Card>
      : report?.running ? <Card style={{ gap: 8 }}><T>A journey is still running on another device, or its data on this phone is gone.</T><Button kind="plain" label="Discard it" disabled={busy} onPress={() => void run(async () => { await server.removeJourney(report.running!); await again(); })} /></Card>
      : <Card style={{ gap: 12 }}><T kind="bold">Destination</T><Choices items={places.map(h => [h.hospital_id, h.name] as [string, string])} value={to} onChange={v => { setTo(v); setError(''); }} /><Tick on={ok} label="No patient is on board, and I agree that this journey is recorded" onPress={() => { setOk(!ok); setError(''); }} /><Button label={busy ? 'Please wait' : 'Start journey'} disabled={busy} onPress={go} /></Card>}
    {last && <Card><T kind="bold">Last journey</T><Fact label="Actual duration" value={last.elapsed_s === null ? 'Not known' : clock(last.elapsed_s)} /><Fact label="RAAHI ETA" value={last.etas.own === undefined ? 'None' : min(last.etas.own)} /><Fact label="Counts" value={last.valid ? `Yes, off by ${clock(last.abs_error_s ?? 0)}` : `No: ${last.why_not}`} last /></Card>}
    {report && <Card><T kind="bold">Accuracy so far</T>{report.providers.map(p => <Fact key={p.provider} label={p.name} value={p.enough ? `${clock(p.mean_abs_s!)} mean, ${clock(p.median_abs_s!)} median` : `Not enough journeys: ${p.valid} of ${report.needed}`} last />)}</Card>}
    <T kind="small">Kept: start, end, duration, RAAHI’s ETA, GPS accuracy and gaps, and the largest distance from the route. Your positions stay on this phone.</T></ScrollView>;
}
