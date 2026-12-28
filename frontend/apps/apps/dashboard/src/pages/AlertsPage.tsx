import type { Raw } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Card, Cols, Column, Facts, km, time, usePoll, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';

const STATE = { informed: ['New', 'critical'], acknowledged: ['Seen by you', 'urgent'], clearing: ['Clearing the way', 'good'] } as const;
/** Emergencies on the road, for the traffic authority. Nothing here is about the patient. */
export function AlertsPage() {
  const toast = useToast(), { map } = useMap(), { data, setData, error, again } = usePoll(() => server.alerts(), 10000, []), [chosen, setChosen] = useState(''), [live, setLive] = useState(true), { busy, error: bad, run } = useRun();
  useEffect(() => server.live(m => {
    if (m.type === 'position') { if (m.alert_id) setData(l => l && l.map(a => (a.id === m.alert_id ? { ...a, position: m.position, eta: m.eta ?? a.eta } : a))); return; }
    if ('text' in m) { if (!m.missed) toast(m.text.en); void again(); }
  }, setLive), [again, setData, toast]);
  const list = data ?? [], current = list.find(a => a.id === chosen) ?? list[0];
  useScene(useMemo(() => ({ trips: list.filter(a => a.position).map(a => ({ id: a.id, line: [], at: [a.position!.lon, a.position!.lat] as [number, number], to: [a.position!.lon, a.position!.lat] as [number, number], label: a.ambulance, on: a.id === current?.id, urgent: a.state === 'informed' })), onPick: (_: string, id: string) => setChosen(id) }), [data, current?.id]));
  const act = (a: Raw.AlertOut, action: Raw.AlertIn['action'], done: string) => void run(async () => { const n = await server.alertAction(a.id, action); setData(l => l && l.map(x => (x.id === n.id ? n : x))); toast(done); });
  return <>{(error || !live) && <p className="banner" role="alert">{error || 'Live updates are reconnecting. The list refreshes every 10 seconds.'}</p>}<Cols title={data && !error ? list.length ? `${list.length} emergenc${list.length === 1 ? 'y' : 'ies'} now` : 'No emergency reported' : 'Emergencies'}>
    <Column side="left"><Card name="Emergencies" sub={error ? (data ? 'Last known' : 'Unavailable') : data ? (list.length ? `${list.length} now` : 'None reported') : 'Loading'} icon="bell">{error && <button className="plain" onClick={() => void again()}>Retry alerts</button>}<div className="queue">{list.map(a => <button key={a.id} className="inc" aria-pressed={a.id === current?.id} onClick={() => { setChosen(a.id); if (a.position) map.focus([a.position.lon, a.position.lat], 14.5); }}><span className="inrow"><b>{a.ambulance}</b><span className={`tag ${STATE[a.state][1]}`}>{STATE[a.state][0]}</span></span><span className="soft">Since {time(a.informed_at)}{a.eta && `, ${Math.round(a.eta.minutes)} min left`}</span></button>)}{data && !error && !list.length && <p>An alert appears here when an ambulance starts an emergency drive in RAAHI.</p>}</div></Card></Column>
    <Column side="right">{current && <section className="card review" aria-label="Selected emergency">
      <div className="eta"><div><strong>{current.eta ? `${Math.max(1, Math.round(current.eta.minutes))} min` : current.ambulance}</strong><span className="soft">{current.eta ? `${current.ambulance}, ${km(current.eta.distance_m)} to the hospital` : 'Its place is not known yet'}</span></div><span className={`tag ${STATE[current.state][1]}`}>{STATE[current.state][0]}</span></div>
      {current.simulated && <span className="tag sim">Demo, not a real emergency</span>}
      <Facts rows={[['Roads', current.route_area.roads.join(', ') || 'Not known yet'], ['Direction', current.route_area.direction?.text.en], ['Told at', time(current.informed_at)], ['Seen at', current.acknowledged_at && time(current.acknowledged_at)], ['Clearing since', current.clearing_at && time(current.clearing_at)], ['Last position', current.position && `${current.position.stale ? 'Old, ' : ''}${current.position.age_s} s ago`]]} />
      <p className="soft small">{current.route_area.note}</p><p className="soft small">Messages to the public are switched off in this prototype.</p>{bad && <p className="err" role="alert">{bad}</p>}
      {current.state === 'informed' && <button className="main" disabled={busy} onClick={() => act(current, 'acknowledge', 'Marked as seen')}>I have seen this</button>}
      {current.state === 'acknowledged' && <button className="main" disabled={busy} onClick={() => act(current, 'clearing', 'Marked as clearing')}>We are clearing the way</button>}
    </section>}</Column><Zoom /></Cols></>;
}
