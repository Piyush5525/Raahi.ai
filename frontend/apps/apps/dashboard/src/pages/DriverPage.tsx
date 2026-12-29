import { lineLength, type LngLat, type Raw, type StepName } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { drivenOn, TurnBanner } from '../components/Directions';
import { Card, Cols, Column, Facts, km, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import { Equipment } from '../driver/Equipment';
import { useRoute, useSpokenTurns, useSpokenWarning } from '../driver/guide';
import { useLabels } from '../driver/labels';
import { ShareCard } from '../driver/ShareCard';
import { RouteNews, Warnings } from '../driver/Warnings';
import { running, STEP, useCases, useWays, type Case } from '../hospital/care';
import { fill, since, useWords } from '../language/driver';
import { useShare } from '../share';

const ORDER = Object.keys(STEP) as StepName[];
const MOVING: StepName[] = ['accepted', 'started', 'reached_patient', 'patient_on_board', 'on_the_way'];

/** The one job of this driver: the next step, where to go, sharing the place, and help. */
export function DriverPage() {
  const { cases, error, replace } = useCases(), toast = useToast(), c = (cases ?? []).find(running), { setJob, fix, state } = useShare();
  const sends = c?.driver_step && MOVING.includes(c.driver_step) ? c.id : null;
  useEffect(() => { if (cases) setJob(sends); }, [sends, cases === null, setJob]);
  return (
    <>
      {error && <p className="banner" role="alert">{error}</p>}
      {c ? <Job key={c.id} c={c} onChange={replace} toast={toast} /> : <Waiting known={!!cases} at={fix && state === 'on' ? [fix.lon, fix.lat] : null} />}
    </>
  );
}

function Waiting({ known, at }: { known: boolean; at: LngLat | null }) {
  const { t } = useWords();
  useScene(useMemo(() => ({ car: at && { at, lost: false } }), [at?.[0], at?.[1]]));
  return (
    <Cols title={known ? t.noJob : t.job}>
      <Column side="right">
        <Card name={t.job} sub={known ? t.none : t.loading} icon="ambulance" fixed>{known && <p>{t.appear}</p>}</Card>
        <ShareCard />
      </Column>
      <Zoom />
    </Cols>
  );
}

function Job({ c, onChange, toast }: { c: Case; onChange(c: Case): void; toast(text: string): void }) {
  const { t } = useWords(), label = useLabels(), { busy, error, setError, run } = useRun(), { map } = useMap(), { inside, state } = useShare();
  const [asking, setAsking] = useState(false), [follow, setFollow] = useState(false);
  const ways = useWays(useMemo(() => [c], [c.id, c.driver_step, c.receiving_hospital?.id, c.status, c.ambulance?.id]));
  const step = c.driver_step, here = c.position, home = c.sending_hospital!, goal = c.receiving_hospital!, next = c.next_step;
  const toPickup = !step || ['accepted', 'started', 'reached_patient'].includes(step), target = toPickup ? home : goal, driving = !!step && MOVING.includes(step);
  const act = (f: () => Promise<Case>, done: string) => void run(async () => { onChange(await f()); toast(done); });

  const at: LngLat | null = here ? [here.lon, here.lat] : null, fresh = !!at && !here?.stale;
  const route = useRoute(ways[c.id], fresh ? at : null, target.id), line = route.shown?.line, steps = route.shown?.steps ?? [];
  const guided = fresh && driving && step !== 'reached_patient' && !!line?.length && steps.length > 0;
  const driven = line && at ? drivenOn(line, at) : 0, wrong = driving && fresh && !!route.shown?.wrongWay, gates = driving ? route.shown?.gates ?? [] : [], lost = driving && (state === 'nowhere' || !!here?.stale);
  useSpokenTurns(steps, driven, `${target.id}:${line?.at(-1)?.join() ?? ''}`, guided);
  useSpokenWarning(t.wrongWay, wrong, true);
  useSpokenWarning(t.gate, gates.length > 0);
  useSpokenWarning(t.gpsLost, lost);

  useScene(useMemo(() => ({
    hospitals: [{ id: home.id, name: home.name, at: [home.lon, home.lat] as LngLat, tone: 'from' as const }, { id: goal.id, name: goal.name, at: [goal.lon, goal.lat] as LngLat, tone: 'to' as const }],
    lines: [...(route.other?.line.length ? [{ id: 'other', line: route.other.line, tone: 'other' as const }] : []), ...(line?.length ? [{ id: 'way', line, tone: 'main' as const, traffic: ways[c.id]?.traffic?.parts }] : [])],
    car: at && { at, lost: !!here?.stale, ...(c.eta ? { big: `${Math.max(1, Math.round(c.eta.minutes))} ${t.min}`, small: km(c.eta.distance_m) } : {}) }, follow: follow && !!at,
  }), [line, route.other, home.id, goal.id, at?.[0], at?.[1], here?.stale, follow, ways[c.id]?.traffic, c.eta?.minutes, c.eta?.distance_m, t]));
  useEffect(() => { map.fit([[home.lon, home.lat], [goal.lon, goal.lat], ...(at ? [at] : [])]); }, [c.id, goal.id, map]);

  const done = step ? ORDER.indexOf(step) : -1, there = inside === goal.id && next === 'reached_hospital';
  return (
    <>
      {guided && <TurnBanner steps={steps} driven={driven} whole={lineLength(line!) * 1000} />}
      <Cols title={next ? fill(t.next, { step: label.step(next) }) : label.stage(c)} first="right">
        <Column side="left">
          <Card name={t.steps} sub={fill(t.doneOf, { n: done + 1, all: ORDER.length })} icon="list">
            <ol className="line stepsdone">{ORDER.map((s, n) => <li key={s} className={n <= done ? 'did' : ''}><span aria-hidden="true">{n <= done ? '✓' : n + 1}</span><span>{n <= done ? label.did(s) : label.step(s)}</span></li>)}</ol>
          </Card>
          <Equipment c={c} busy={busy} onSave={items => act(() => server.equipmentCheck(c.id, items), t.checked)} />
        </Column>
        <Column side="right">
          <section className="card review" aria-label={t.job}>
            <div className="eta">
              <div><strong>{c.eta ? `${Math.max(1, Math.round(c.eta.minutes))} ${t.min}` : c.patient_code}</strong><span className="soft">{c.eta && `(${t.estimate}) `}{toPickup ? t.pickUp : t.driveTo} {target.name}</span></div>
              {c.priority && <span className={`tag ${c.priority}`}>{t.priority[c.priority]}</span>}
            </div>
            <Warnings wrong={wrong} lost={lost} gates={gates} />
            {(route.change || route.kept) && <RouteNews change={route.change} kept={route.kept} onKeep={route.keep} onNew={route.accept} />}
            <Facts rows={[
              [t.now, label.stage(c)], [t.code, c.patient_code], [t.needs, (c.needs ?? []).map(n => (n === 'other' ? c.other_need || label.need('other') : label.need(n))).join(', ')], [t.said, t.answers[c.hospital_answer.state]],
              [t.entrance, c.readiness?.entry_gate], [t.position, here ? `${here.stale ? t.old : ''}${since(t, here.age_s)}` : driving ? t.notShared : null],
            ]} />
            {there && <p className="note" role="status"><b>{t.thereQ}</b><br />{t.thereA}</p>}
            {error && <p className="err" role="alert">{error}</p>}
            {next && <button className="main big" disabled={busy} onClick={() => act(() => server.step(c.id, next), label.did(next))}>{label.step(next)}</button>}
            {!next && c.status === 'waiting_for_confirmation' && <p className="note">{t.handed}</p>}
            {at && driving && <button className="plain" aria-pressed={follow} onClick={() => setFollow(!follow)}>{follow ? t.free : t.keepMe}</button>}
            {asking ? (
              <fieldset>
                <legend>{t.whatNeed}</legend>
                <div className="pick">
                  {label.help.map(([k, text]) => <button key={k} disabled={busy} onClick={() => { setAsking(false); act(() => server.askHelp(c.id, k as Raw.HelpIn['kind'] & string), t.helpSent); }}>{text}</button>)}
                  <button onClick={() => setAsking(false)}>{t.back}</button>
                </div>
              </fieldset>
            ) : c.status === 'open' && <button className="link" onClick={() => { setAsking(true); setError(''); }}>{c.help ? (c.help.seen_at ? t.helpComing : t.helpAsked) : t.needHelp}</button>}
            <p className="soft small">{line?.length ? t.previewOnly : t.noLine} {t.signsFirst}</p>
          </section>
          <ShareCard />
        </Column>
        <Zoom />
      </Cols>
    </>
  );
}
