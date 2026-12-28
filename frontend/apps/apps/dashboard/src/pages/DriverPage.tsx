import { errorText, toLine, type LngLat, type Raw, type StepName, type TripView } from '@raahi/shared';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Card, Column, Facts, km, minutes, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import { HELP, KIT, NEED, PRIORITY, running, stage, STEP, useCases, type Case } from '../hospital/care';

const ALERT: Record<string, string> = { route_changed: 'New route', warning: 'Unconfirmed report ahead', partial: 'Partly blocked ahead', gate: 'Gate on this route, not confirmed open', offer: 'A faster way is available', no_route: 'No open route', gps_lost: 'Position lost' };
const DRIVING: StepName[] = ['started', 'patient_on_board', 'on_the_way'], ORDER = Object.keys(STEP) as StepName[], KEY = 'raahi.guide';
/** The one job of this driver: the next step, the way there, and help. */
export function DriverPage() {
  const { cases, error, replace } = useCases(), toast = useToast(), c = (cases ?? []).find(running);
  return <>{error && <p className="banner" role="alert">{error}</p>}{c ? <Job key={c.id} c={c} onChange={replace} toast={toast} /> : <div className="cols"><Column side="right"><Card name="My job" sub={cases ? 'Nothing right now' : 'Loading'} icon="ambulance" fixed>{cases && <p>You have no job. A new one appears here by itself.</p>}</Card></Column><Zoom /></div>}</>;
}
function Job({ c, onChange, toast }: { c: Case; onChange(c: Case): void; toast(t: string): void }) {
  const { busy, error, setError, run } = useRun(), { map } = useMap(), [gps, setGps] = useState(''), [trip, setTrip] = useState<TripView | null>(null), [linked, setLinked] = useState(true), [asking, setAsking] = useState(false), [follow, setFollow] = useState(true), seq = useRef(Date.now()), active = useRef('');
  const step = c.driver_step, here = c.position, home = c.sending_hospital!, goal = c.receiving_hospital!, toPickup = !step || ['accepted', 'started', 'reached_patient'].includes(step), target = toPickup ? home : goal, driving = !!step && DRIVING.includes(step);
  active.current = trip?.status === 'active' ? trip.id : '';
  const act = (f: () => Promise<Case>, done: string) => void run(async () => { onChange(await f()); toast(done); });
  const next = c.next_step;

  // the phone's own position goes to the case, and to the guidance when it runs. Never while a simulated ambulance drives.
  const simulated = !!here?.simulated && !here.stale;
  useEffect(() => {
    if (!driving || simulated || !('geolocation' in navigator)) return;
    let last = 0;
    const id = navigator.geolocation.watchPosition(p => {
      if (Date.now() - last < 3000) return; last = Date.now();
      const at = { lat: p.coords.latitude, lon: p.coords.longitude };
      server.sendPosition(c.id, { ...at, seq: Date.now(), age_s: Math.max(0, (Date.now() - p.timestamp) / 1000) }).then(() => setGps('')).catch(e => setGps(errorText(e)));
      if (active.current) server.tripLocation(active.current, { seq: ++seq.current, ...at, ...(p.coords.heading === null || Number.isNaN(p.coords.heading) ? {} : { heading: p.coords.heading }) }).then(setTrip).catch(() => {});
    }, () => { setGps('Position not available. Allow it in the browser, or drive without guidance.'); if (active.current) server.tripLocation(active.current, { seq: ++seq.current, gps_lost: true }).then(setTrip).catch(() => {}); }, { enableHighAccuracy: true, maximumAge: 2000, timeout: 15000 });
    return () => navigator.geolocation.clearWatch(id);
  }, [c.id, driving, simulated]);
  // a simulated ambulance is followed by the guidance in the same way
  useEffect(() => { if (simulated && here && active.current) server.tripLocation(active.current, { seq: ++seq.current, lat: here.lat, lon: here.lon }).then(setTrip).catch(() => {}); }, [here?.at, simulated]);
  // guidance that was running is found again after a refresh
  useEffect(() => { let id = ''; try { const k = JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as { trip: string; for: string } | null; if (k?.for === `${c.id}|${target.id}`) id = k.trip; } catch { /* private window */ } setTrip(null); if (id) server.trip(id).then(t => { if (t.status === 'active') setTrip(t); }).catch(() => {}); }, [c.id, target.id]);
  const tripId = trip?.status === 'active' ? trip.id : '';
  useEffect(() => (tripId ? server.tripEvents(tripId, setTrip, setLinked) : undefined), [tripId]);
  const guide = () => void run(async () => {
    if (!here || here.stale) throw new Error('no position');
    const t = await server.startTrip([here.lat, here.lon], [target.lat, target.lon]); setTrip(t); try { sessionStorage.setItem(KEY, JSON.stringify({ trip: t.id, for: `${c.id}|${target.id}` })); } catch { /* private window */ }
  });
  const stop = () => void run(async () => { if (trip) await server.endTrip(trip.id).catch(() => {}); setTrip(null); });
  const offer = (yes: boolean) => void run(async () => { if (trip?.offer) setTrip(await server.detour(trip.id, trip.offer.id, yes)); });

  const at: LngLat | null = here ? [here.lon, here.lat] : null, line = useMemo(() => (trip?.route ? toLine(trip.route.coords) : []), [trip?.route]);
  useScene(useMemo(() => ({
    hospitals: [{ id: home.id, name: home.name, at: [home.lon, home.lat] as LngLat, tone: 'from' as const }, { id: goal.id, name: goal.name, at: [goal.lon, goal.lat] as LngLat, tone: 'to' as const }],
    lines: [{ id: 'way', line, tone: 'main' as const }, ...(trip?.offer ? [{ id: 'offer', line: toLine(trip.offer.coords), tone: 'other' as const }] : []), ...(trip?.closed ?? []).map((l, n) => ({ id: `shut${n}`, line: toLine(l), tone: 'closed' as const }))],
    car: at && { at, lost: !!here?.stale || trip?.gps_ok === false }, follow: follow && !!tripId,
  }), [line, trip?.offer, trip?.closed, trip?.gps_ok, at?.[0], at?.[1], here?.stale, follow, tripId]));
  useEffect(() => { map.fit([[home.lon, home.lat], [goal.lon, goal.lat], ...(at ? [at] : [])]); }, [c.id]);

  const done = step ? ORDER.indexOf(step) : -1, simulate = (a: 'start' | 'stop') => void run(async () => { await server.simulatedDrive(c.id, a); toast(a === 'start' ? 'SIMULATION: a made-up position is used' : 'Simulation stopped'); });
  return <div className="cols"><Column side="left"><Card name="Steps" sub={`${done + 1} of ${ORDER.length} done`} icon="list"><ol className="line stepsdone">{ORDER.map((s, n) => <li key={s} className={n <= done ? 'did' : ''}><span aria-hidden="true">{n <= done ? '✓' : n + 1}</span><span>{n <= done ? STEP[s].done : STEP[s].todo}</span></li>)}</ol></Card>
    <Equipment c={c} busy={busy} onSave={items => act(() => server.equipmentCheck(c.id, items), 'Checked')} /></Column>
    <Column side="right"><section className="card review" aria-label="My job">
      <div className="eta"><div><strong>{trip?.route ? minutes(trip.route.eta_s) : c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} min` : c.patient_code}</strong><span className="soft">{toPickup ? 'Pick up at' : 'Drive to'} {target.name}</span></div>{c.priority && <span className={`tag ${c.priority}`}>{PRIORITY[c.priority]}</span>}</div>
      {(c.simulated || simulated) && <span className="tag sim">{simulated ? 'Simulated position' : 'Demo job, not a real patient'}</span>}
      {trip && !linked && <p className="note">Live updates are reconnecting. Follow the road signs.</p>}
      {trip?.next_turn && <div className="turn"><b>{km(trip.next_turn.in_m)}</b><span>{/^(left|right)$/.test(trip.next_turn.action) ? `Turn ${trip.next_turn.action}` : trip.next_turn.action.replace(/^./, x => x.toUpperCase())}{trip.next_turn.road && `, ${trip.next_turn.road}`}</span></div>}
      {trip && !trip.route && <p className="note">{trip.message || 'No open route was found. Use your judgement or call control.'}</p>}
      {trip?.alerts.map(a => <p key={a.id} className="note"><b>{ALERT[a.kind] ?? a.kind.replaceAll('_', ' ')}</b>{a.road && <><br />{a.road}</>}</p>)}
      {trip?.offer && <fieldset><legend>Another way saves {minutes(trip.offer.saving_s)}</legend><div className="two"><button className="plain" disabled={busy} onClick={() => offer(false)}>Keep my route</button><button className="main" disabled={busy} onClick={() => offer(true)}>Take it</button></div></fieldset>}
      <Facts rows={[['Now', stage(c)[0]], ['Code', c.patient_code], ['Needs', (c.needs ?? []).map(n => (n === 'other' ? c.other_need || 'Other' : NEED[n])).join(', ')], ['Hospital said', { waiting: 'No answer yet', accepted: 'Accepted', accepted_with_limits: 'Accepted with limits', declined: 'Declined' }[c.hospital_answer.state]], ['Hospital entrance', c.readiness?.entry_gate]]} />
      {gps && driving && !simulated && <p className="soft small" role="status">{gps}</p>}
      {error && <p className="err" role="alert">{error}</p>}
      {next && <button className="main big" disabled={busy} onClick={() => act(() => server.step(c.id, next), STEP[next].done)}>{STEP[next].todo}</button>}
      {!next && c.status === 'waiting_for_confirmation' && <p className="note">Handed over. The hospital must confirm it.</p>}
      {driving && (tripId ? <div className="two"><button className="plain" aria-pressed={follow} onClick={() => setFollow(!follow)}>{follow ? 'Free the map' : 'Follow me'}</button><button className="plain" onClick={stop}>End guidance</button></div> : <button className="plain" disabled={busy || !here || here.stale} onClick={guide}>{here && !here.stale ? 'Show the way' : 'Waiting for a position'}</button>)}
      {asking ? <fieldset><legend>What do you need?</legend><div className="pick">{Object.entries(HELP).map(([k, t]) => <button key={k} disabled={busy} onClick={() => { setAsking(false); act(() => server.askHelp(c.id, k as Raw.HelpIn['kind'] & string), 'The ambulance service was asked for help'); }}>{t}</button>)}<button onClick={() => setAsking(false)}>Back</button></div></fieldset> : c.status === 'open' && <button className="link" onClick={() => { setAsking(true); setError(''); }}>{c.help ? (c.help.seen_at ? 'Help is coming. Ask again' : 'Help was asked') : 'I need help'}</button>}
      {c.simulated && driving && <fieldset className="simbox"><legend>Demo only</legend><div className="two"><button className="plain" onClick={() => simulate('start')}>Simulate the drive</button><button className="plain" onClick={() => simulate('stop')}>Stop it</button></div></fieldset>}
      <p className="soft small">Routes are not checked for ambulances. Road signs and your judgement come first.</p>
    </section></Column><Zoom /></div>;
}
function Equipment({ c, busy, onSave }: { c: Case; busy: boolean; onSave(items: Raw.EquipmentIn['items']): void }) {
  const need = c.equipment_needed ?? [], [on, setOn] = useState<Record<string, boolean>>(() => c.equipment_check?.items ?? {});
  if (!need.length) return null;
  return <Card name="Equipment" sub={c.equipment_check ? (c.equipment_check.missing.length ? 'Something is missing' : 'Checked') : 'Please check'} icon="list"><fieldset className="needs"><legend>Tick what is on board</legend>{need.map(n => <label key={n.id}><input type="checkbox" checked={!!on[n.id]} onChange={e => setOn({ ...on, [n.id]: e.target.checked })} /><b>{KIT[n.id] ?? n.label.en}</b></label>)}</fieldset><button className="plain" disabled={busy} onClick={() => onSave(Object.fromEntries(need.map(n => [n.id, !!on[n.id]])))}>Save the check</button></Card>;
}
