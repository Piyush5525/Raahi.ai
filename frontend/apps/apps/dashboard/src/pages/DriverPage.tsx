import { lineLength, type LngLat, type Raw, type StepName } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { drivenOn, TurnBanner } from '../components/Directions';
import { ago, Card, Cols, Column, Facts, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import { HELP, KIT, NEED, PRIORITY, running, stage, STEP, useCases, useWays, type Case } from '../hospital/care';
import { useShare, type ShareState } from '../share';

const ORDER = Object.keys(STEP) as StepName[], MOVING: StepName[] = ['accepted', 'started', 'reached_patient', 'patient_on_board', 'on_the_way'];
/** The one job of this driver: the next step, where to go, sharing the place, and help. */
export function DriverPage() {
  const { cases, error, replace } = useCases(), toast = useToast(), c = (cases ?? []).find(running), { setJob, fix, state } = useShare();
  const sends = c?.driver_step && MOVING.includes(c.driver_step) ? c.id : null;
  useEffect(() => { if (cases) setJob(sends); }, [sends, cases === null, setJob]);
  return <>{error && <p className="banner" role="alert">{error}</p>}{c ? <Job key={c.id} c={c} onChange={replace} toast={toast} /> : <Waiting known={!!cases} at={fix && state === 'on' ? [fix.lon, fix.lat] : null} />}</>;
}
function Waiting({ known, at }: { known: boolean; at: LngLat | null }) {
  useScene(useMemo(() => ({ car: at && { at, lost: false } }), [at?.[0], at?.[1]]));
  return <Cols title={known ? 'No job right now' : 'My job'}><Column side="right"><Card name="My job" sub={known ? 'None right now' : 'Loading'} icon="ambulance" fixed>{known && <p>New assignments appear here automatically.</p>}</Card><ShareCard /></Column><Zoom /></Cols>;
}
const SAY: Record<ShareState, [string, string]> = {
  off: ['Off', 'The ambulance service cannot see where you are.'], asking: ['Asking', 'Waiting for this device to give its place. Allow it if the browser asks.'], on: ['On', 'The ambulance service, and the hospitals of your job, see where you are.'],
  denied: ['Not allowed', 'This browser may not use your place. Allow “Location” for this page in the browser’s settings, then try again.'], nowhere: ['No signal', 'This device cannot tell where it is right now. Your last place is shown to others as old.'],
  unsafe: ['Not possible here', 'Browsers share a place only on a secure page (https), or on this computer itself. See LOCAL_SETUP.md for a phone.'], failed: ['Not sent', 'The last place did not reach the server. It is tried again.'],
};
/** On and off for sharing the place, and honestly what happens with it. */
function ShareCard() {
  const s = useShare(), on = s.state !== 'off', [head, text] = SAY[s.state], late = s.sentAt > 0 && (Date.now() - s.sentAt) / 1000;
  return <section className="card" aria-label="GPS tracking" data-share-state={s.state}><div className="cardhead"><span className="tile live" data-on={s.state === 'on'} /><div><h2>GPS tracking</h2><p role="status">{head}</p></div><button className="switch" role="switch" aria-checked={on} aria-label="GPS tracking" onClick={on ? s.stop : s.start}><i /></button></div>
    <p className="small">{text}</p>{on && <Facts rows={[['Last sent', late === false ? 'Nothing yet' : ago(late)], ['Accuracy', s.fix?.accuracy_m ? `${Math.round(s.fix.accuracy_m)} m` : null]]} />}{s.error && <p className="err" role="alert">{s.error}</p>}{(s.state === 'denied' || s.state === 'nowhere') && <button className="plain" onClick={s.start}>Try again</button>}
    {on && <p className="soft small">Keep this page open. A browser stops sending when the phone is locked or the page is closed.</p>}</section>;
}
function Job({ c, onChange, toast }: { c: Case; onChange(c: Case): void; toast(t: string): void }) {
  const { busy, error, setError, run } = useRun(), { map } = useMap(), { inside } = useShare(), [asking, setAsking] = useState(false), [follow, setFollow] = useState(false), ways = useWays(useMemo(() => [c], [c.id, c.driver_step, c.receiving_hospital?.id, c.status, c.ambulance?.id]));
  const step = c.driver_step, here = c.position, home = c.sending_hospital!, goal = c.receiving_hospital!, toPickup = !step || ['accepted', 'started', 'reached_patient'].includes(step), target = toPickup ? home : goal, driving = !!step && MOVING.includes(step), next = c.next_step;
  const act = (f: () => Promise<Case>, done: string) => void run(async () => { onChange(await f()); toast(done); });
  const at: LngLat | null = here ? [here.lon, here.lat] : null, line = ways[c.id]?.line, steps = ways[c.id]?.steps ?? [];
  useScene(useMemo(() => ({
    hospitals: [{ id: home.id, name: home.name, at: [home.lon, home.lat] as LngLat, tone: 'from' as const }, { id: goal.id, name: goal.name, at: [goal.lon, goal.lat] as LngLat, tone: 'to' as const }],
    lines: line?.length ? [{ id: 'way', line, tone: 'main' as const }] : [], car: at && { at, lost: !!here?.stale }, follow: follow && !!at,
  }), [line, home.id, goal.id, at?.[0], at?.[1], here?.stale, follow]));
  useEffect(() => { map.fit([[home.lon, home.lat], [goal.lon, goal.lat], ...(at ? [at] : [])]); }, [c.id, goal.id, map]);

  const done = step ? ORDER.indexOf(step) : -1, there = inside === goal.id && next === 'reached_hospital';
  return <>{at && !here?.stale && driving && step !== 'reached_patient' && line && steps.length > 0 && <TurnBanner steps={steps} driven={drivenOn(line, at)} whole={lineLength(line) * 1000} />}<Cols title={next ? `Next: ${STEP[next].todo}` : stage(c)[0]} first="right"><Column side="left"><Card name="Steps" sub={`${done + 1} of ${ORDER.length} done`} icon="list"><ol className="line stepsdone">{ORDER.map((s, n) => <li key={s} className={n <= done ? 'did' : ''}><span aria-hidden="true">{n <= done ? '✓' : n + 1}</span><span>{n <= done ? STEP[s].done : STEP[s].todo}</span></li>)}</ol></Card>
    <Equipment c={c} busy={busy} onSave={items => act(() => server.equipmentCheck(c.id, items), 'Checked')} /></Column>
    <Column side="right"><section className="card review" aria-label="My job">
      <div className="eta"><div><strong>{c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} min` : c.patient_code}</strong><span className="soft">{toPickup ? 'Pick up at' : 'Drive to'} {target.name}</span></div>{c.priority && <span className={`tag ${c.priority}`}>{PRIORITY[c.priority]}</span>}</div>
      <Facts rows={[['Now', stage(c)[0]], ['Code', c.patient_code], ['Needs', (c.needs ?? []).map(n => (n === 'other' ? c.other_need || 'Other' : NEED[n])).join(', ')], ['Hospital said', { waiting: 'No answer yet', accepted: 'Accepted', accepted_with_limits: 'Accepted with limits', declined: 'Declined' }[c.hospital_answer.state]], ['Hospital entrance', c.readiness?.entry_gate], ['Your position', here ? `${here.stale ? 'Old, ' : ''}${ago(here.age_s)}` : driving ? 'Not shared' : null]]} />
      {there && <p className="note" role="status"><b>Are you at the hospital?</b><br />Your phone is inside its grounds. Tap the button when you have arrived.</p>}
      {error && <p className="err" role="alert">{error}</p>}
      {next && <button className="main big" disabled={busy} onClick={() => act(() => server.step(c.id, next), STEP[next].done)}>{STEP[next].todo}</button>}
      {!next && c.status === 'waiting_for_confirmation' && <p className="note">Handed over. The hospital must confirm it.</p>}
      {at && driving && <button className="plain" aria-pressed={follow} onClick={() => setFollow(!follow)}>{follow ? 'Free the map' : 'Keep me in the middle'}</button>}
      {asking ? <fieldset><legend>What do you need?</legend><div className="pick">{Object.entries(HELP).map(([k, t]) => <button key={k} disabled={busy} onClick={() => { setAsking(false); act(() => server.askHelp(c.id, k as Raw.HelpIn['kind'] & string), 'The ambulance service was asked for help'); }}>{t}</button>)}<button onClick={() => setAsking(false)}>Back</button></div></fieldset> : c.status === 'open' && <button className="link" onClick={() => { setAsking(true); setError(''); }}>{c.help ? (c.help.seen_at ? 'Help is coming. Ask again' : 'Help was asked') : 'I need help'}</button>}
      <p className="soft small">{line?.length ? 'Route preview with assumed speeds. Not navigation, not checked for ambulances.' : 'No route is shown: it needs your position.'} Road signs and your judgement come first.</p>
    </section><ShareCard /></Column><Zoom /></Cols></>;
}
function Equipment({ c, busy, onSave }: { c: Case; busy: boolean; onSave(items: Raw.EquipmentIn['items']): void }) {
  const need = c.equipment_needed ?? [], [on, setOn] = useState<Record<string, boolean>>(() => c.equipment_check?.items ?? {});
  if (!need.length) return null;
  return <Card name="Equipment" sub={c.equipment_check ? (c.equipment_check.missing.length ? 'Something is missing' : 'Checked') : 'Please check'} icon="list"><fieldset className="needs"><legend>Tick what is on board</legend>{need.map(n => <label key={n.id}><input type="checkbox" checked={!!on[n.id]} onChange={e => setOn({ ...on, [n.id]: e.target.checked })} /><b>{KIT[n.id] ?? n.label.en}</b></label>)}</fieldset><button className="plain" disabled={busy} onClick={() => onSave(Object.fromEntries(need.map(n => [n.id, !!on[n.id]])))}>Save the check</button></Card>;
}
