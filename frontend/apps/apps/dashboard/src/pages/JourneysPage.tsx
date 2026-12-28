import { begin, step, summary, type JourneyRow, type JourneyRun } from '@raahi/shared';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useMap } from '../components/CityMap';
import { ago, Facts, minutes, time, Tip, usePoll, useRun, useToast } from '../components/ui';
import { server } from '../config';

const KEY = 'raahi.journey', load = (): JourneyRun | null => { try { return JSON.parse(localStorage.getItem(KEY) ?? 'null') as JourneyRun | null; } catch { return null; } };
const keep = (r: JourneyRun | null) => { try { if (r) localStorage.setItem(KEY, JSON.stringify(r)); else localStorage.removeItem(KEY); } catch { /* private window */ } };
const clockOf = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`, day = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
/** Ordinary drives without a patient, to see how good the estimates are. The places stay on this device. */
export function JourneysPage() {
  const report = usePoll(() => server.journeys(), 30000, []), places = usePoll(() => server.hospitals(), 300000, []), { kind } = useMap(), toast = useToast(), { busy, error, setError, run } = useRun();
  const [on, setOn] = useState<JourneyRun | null>(load), [to, setTo] = useState(''), [ok, setOk] = useState(false), [bad, setBad] = useState(''), [, tick] = useState(0), [last, setLast] = useState<{ row: JourneyRow; other: JourneyRun['other'] } | null>(null), live = useRef(on);
  const put = useCallback((r: JourneyRun | null) => { live.current = r; setOn(r); keep(r); }, []);
  useEffect(() => { if (!on) return; const t = setInterval(() => tick(n => n + 1), 1000); return () => clearInterval(t); }, [!on]);
  useEffect(() => {
    if (!on) return; if (!isSecureContext || !('geolocation' in navigator)) return setBad('This browser gives no position here.');
    const id = navigator.geolocation.watchPosition(p => { setBad(''); if (live.current) put(step(live.current, { lat: p.coords.latitude, lon: p.coords.longitude, at: p.timestamp, accuracy_m: Number.isFinite(p.coords.accuracy) ? p.coords.accuracy : null })); }, e => setBad(e.code === 1 ? 'Location is not allowed for this page.' : 'No GPS signal.'), { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 });
    return () => navigator.geolocation.clearWatch(id);
  }, [on?.id, put]);
  const start = () => {
    if (!to) return setError('Choose the destination.'); if (!ok) return setError('Confirm that this is a drive without a patient.');
    if (!isSecureContext || !('geolocation' in navigator)) return setError('This browser gives no position here. Use this computer’s own address or the phone app.');
    void run(async () => {
      const p = await new Promise<GeolocationPosition>((done, fail) => navigator.geolocation.getCurrentPosition(done, () => fail(new Error('No position. Allow location for this page and try again.')), { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }));
      const s = await server.startJourney(to, { lat: p.coords.latitude, lon: p.coords.longitude, age_s: Math.max(0, (Date.now() - p.timestamp) / 1000) }, kind === 'google' || kind === 'mapbox' ? kind : undefined);
      setLast(null); setOk(false); put(begin(s, places.data?.find(h => h.hospital_id === to)?.name ?? to, Date.now())); void report.again();
    });
  };
  const end = (finished: boolean) => void run(async () => { const r = live.current!; const row = await server.endJourney(r.id, summary(r, Date.now(), finished)); setLast({ row, other: r.other }); put(null); toast(finished ? 'Journey saved' : 'Journey stopped'); void report.again(); });
  const d = report.data, lost = on && (Date.now() - on.lastAt) / 1000 > on.gapS;
  return <div className="page card"><div className="inner"><div className="inrow"><h2>Test journeys</h2><Tip about="what is kept">Kept: start, end, duration, RAAHI’s ETA, GPS accuracy and gaps, and the largest distance from the route. Your positions stay on this device. ETAs of Google and Mapbox are shown on this page only; their terms do not allow them to be stored.</Tip></div>
    <p>Compare the estimated and the actual time of an ordinary drive. Never with a patient, and never touched by the person who drives.</p>
    {(report.error || error) && <p className="err" role="alert">{error || report.error}</p>}
    {on ? <section className="journey" aria-label="Journey running"><div className="eta"><div><strong>{clockOf((Date.now() - on.startedAt) / 1000)}</strong><span className="soft">to {on.destination}</span></div><span className={`tag ${on.reachedAt ? 'good' : lost ? 'urgent' : 'good'}`}>{on.reachedAt ? 'Destination reached' : lost ? 'GPS signal lost' : 'GPS active'}</span></div>
      <Facts rows={[['RAAHI ETA at departure', minutes(on.etaS)], [on.other ? `${on.other.name} ETA` : '', on.other && `${minutes(on.other.seconds)} (not stored)`], ['Positions', on.fixes], ['Last position', on.fixes ? ago((Date.now() - on.lastAt) / 1000) : 'None yet'], ['Mean accuracy', on.accuracyN ? `${Math.round(on.accuracySum / on.accuracyN)} m` : null], ['GPS gaps', on.gaps], ['Off the route', on.deviation === null ? null : `up to ${Math.round(on.deviation)} m`]]} />
      {bad && <p className="err" role="alert">{bad}</p>}<p className="soft small">Keep this page open and the screen on.</p><div className="two"><button className="plain" disabled={busy} onClick={() => end(false)}>Stop, do not compare</button><button className="main" disabled={busy} onClick={() => end(true)}>End journey</button></div></section>
      : d?.running ? <p className="note">A journey is still running on another device, or its data on this one is gone. <button className="plain" onClick={() => void run(async () => { await server.removeJourney(d.running!); await report.again(); })}>Discard it</button></p>
      : <form className="journey" onSubmit={e => { e.preventDefault(); start(); }}><label>Destination<select value={to} onChange={e => { setTo(e.target.value); setError(''); }}><option value="">Choose a hospital</option>{places.data?.map(h => <option key={h.hospital_id} value={h.hospital_id}>{h.name}</option>)}</select></label>
        <label className="tick"><input type="checkbox" checked={ok} onChange={e => { setOk(e.target.checked); setError(''); }} />No patient is on board, and I agree that this journey is recorded</label><button className="main" disabled={busy}>{busy ? 'Waiting for the position' : 'Start journey'}</button></form>}
    {last && <section className="journey" aria-label="Last journey"><h3>Last journey</h3><Facts rows={[['Actual duration', last.row.elapsed_s !== null && clockOf(last.row.elapsed_s)], ['RAAHI ETA', last.row.etas.own !== undefined && `${minutes(last.row.etas.own)}${last.row.abs_error_s === null ? '' : `, off by ${clockOf(last.row.abs_error_s)}`}`], [last.other?.name ?? '', last.other && last.row.valid && last.row.elapsed_s !== null && `${minutes(last.other.seconds)}, off by ${clockOf(Math.abs(last.row.elapsed_s - last.other.seconds))}. Not stored`], ['Counts', last.row.valid ? 'Yes' : `No: ${last.row.why_not}`]]} /></section>}
    {d && <><h3>Accuracy so far</h3><ul className="figures">{d.providers.map(p => <li key={p.provider} className={p.enough ? '' : 'none'}><span>{p.name}</span>{p.enough ? <><b>{clockOf(p.mean_abs_s!)}</b><small>Mean absolute error (min:s). Median {clockOf(p.median_abs_s!)}, {p.mean_pct}% of the duration, {p.valid} journeys</small></> : <><b className="unknown">Not enough journeys</b><small>{p.why}</small></>}</li>)}</ul>
      <p className="soft small">{d.closest ? `Closest on average: ${d.providers.find(p => p.provider === d.closest)?.name}.` : d.why}</p>
      <h3>My journeys</h3>{d.mine.length ? <div className="tablebox"><table><thead><tr><th>Start</th><th>Actual</th><th>RAAHI ETA</th><th>Error</th><th>GPS</th><th>Compared</th><th><span className="vh">Remove</span></th></tr></thead><tbody>{d.mine.map(j => <tr key={j.id}><td data-label="Start">{day(j.started_at)}, {time(j.started_at)}</td><td data-label="Actual">{j.elapsed_s === null ? 'Running' : clockOf(j.elapsed_s)}</td><td data-label="RAAHI ETA">{j.etas.own === undefined ? 'None' : minutes(j.etas.own)}</td><td data-label="Error">{j.abs_error_s === null ? '–' : `${clockOf(j.abs_error_s)} (${j.error_pct}%)`}</td><td data-label="GPS">{j.gps_share === null ? '–' : `${Math.round(j.gps_share * 100)}% of the time${j.accuracy_mean_m === null ? '' : `, ±${Math.round(j.accuracy_mean_m)} m`}`}</td><td data-label="Compared">{j.valid ? 'Yes' : j.why_not}</td><td data-label=""><button className="link" disabled={busy || j.id === on?.id} onClick={() => void run(async () => { await server.removeJourney(j.id); await report.again(); })}>Remove</button></td></tr>)}</tbody></table></div> : <p className="empty">No journey is recorded yet.</p>}</>}</div></div>;
}
