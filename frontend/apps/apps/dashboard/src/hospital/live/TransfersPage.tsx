import { useCallback, useEffect, useMemo, useState } from 'react';
import { lineLength, type LngLat } from '@raahi/shared';
import { useMap, useScene } from '../../components/CityMap';
import { drivenOn, TurnBanner } from '../../components/Directions';
import { useShell } from '../../components/shell';
import { TrafficKey } from '../../components/TrafficKey';
import { Cols, km, usePoll, Zoom } from '../../components/ui';
import { server } from '../../config';
import { AHEAD_COLOR, measured } from '../../model/ahead';
import { HAS_TRAFFIC, type CityTrip, type Line, type Spot } from '../../model/engine';
import { running, useCases, useWays, type Case } from '../care';
import { where } from '../parts';
import { CasePanel } from './CasePanel';
import { ListPanel, WORDS, type Side } from './ListPanel';
import { NextHour } from './NextHour';
import { arrived, minutesOf } from './facts';
import '../hospital.css';

export const chosenKey = 'raahi.chosen';
const remembered = () => { try { return sessionStorage.getItem(chosenKey) ?? ''; } catch { return ''; } };
const at = (p: { lon: number; lat: number }): LngLat => [p.lon, p.lat];

/** The live map of transfers, for both hospital roles and for the ambulance service. */
export function TransfersPage({ role }: { role: string }) {
  const { cases, error, live, at: updated, replace } = useCases();
  const { map, kind } = useMap(), { follow, setFollow, setCanFollow, query } = useShell();
  const [chosen, setChosen] = useState(remembered), [opened, setOpened] = useState(false);
  const fleet = usePoll(() => (role === 'ambulance_service' ? server.fleet() : Promise.resolve([])), 10000, [role]);

  const open = useMemo(() => (cases ?? []).filter(running).sort((a, b) => Number(!!b.next_action) - Number(!!a.next_action)), [cases]);
  const current = open.find(c => c.id === chosen) ?? open[0], ways = useWays(open), way = current && ways[current.id];
  const found = useMemo(() => open.filter(c => `${c.patient_code} ${c.sending_hospital?.name} ${c.receiving_hospital?.name} ${c.ambulance?.id ?? ''} ${c.ambulance?.driver_name ?? ''}`.toLowerCase().includes(query.trim().toLowerCase())), [open, query]);

  const pick = useCallback((id: string) => { setChosen(id); setOpened(true); try { sessionStorage.setItem(chosenKey, id); } catch { /* private window */ } }, []);
  useScene(useMemo(() => ({
    hospitals: hospitalsOf(open, current),
    trips: [...open.filter(c => c.ambulance && c.receiving_hospital).map(c => tripOf(c, c.id === current?.id, ways[c.id])), ...(fleet.data ?? []).filter(a => a.free && a.lat !== null && a.lon !== null && a.tracking?.state !== 'off').map(a => freeTrip(a.id, [a.lon!, a.lat!], where(a)))],
    lines: way ? measured(way.line, way.traffic?.parts).map((p, n): Line => ({ id: `ahead${n}`, line: p.line, tone: 'seg', color: AHEAD_COLOR[p.level] })) : [],
    onPick: (what: string, id: string) => { if (what === 'trip' && !id.startsWith('free-')) pick(id); },
  }), [open, current, ways, way, fleet.data, pick]));

  // both hospitals and the ambulance in sight, unless the map rides behind it
  const place = current?.position, spot = place && `${place.lon},${place.lat}`;
  useEffect(() => { if (current && !follow) map.fit([current.sending_hospital, current.receiving_hospital, current.position].filter(p => !!p).map(at)); }, [current?.id, current?.receiving_hospital?.id, follow, map]);
  const ready = !!current?.ambulance && !!place;
  useEffect(() => { setCanFollow(ready); if (!ready) setFollow(false); return () => setCanFollow(false); }, [ready, setCanFollow, setFollow]);
  const turns = follow && !!way && way.steps.length > 0 && !!place && !place.stale && !!current && !arrived(current);
  useEffect(() => { if (follow && current && ready) map.follow(current.id); }, [follow, current?.id, ready, spot, kind, turns, map]);

  // the colours on the map are those of every way that is drawn, not only of the chosen one
  const seen = Object.values(ways).filter(w => w.line.length > 1), parts = seen.flatMap(w => w.traffic?.parts ?? [{ fromKm: 0, toKm: 1, level: 'unknown' as const }]);
  // a map with live traffic of its own shows it already: a key that says "no live traffic" beside it would only confuse
  const keyed = seen.length > 0 && (!HAS_TRAFFIC[kind] || parts.some(p => p.level !== 'unknown'));
  // another content in the sheet of a phone starts at its top
  useEffect(() => { document.querySelector('.cols > .sheet')?.scrollTo(0, 0); }, [opened, follow, current?.id]);
  const side: Side = role === 'receiving_hospital' ? 'coming' : role === 'sending_hospital' ? 'leaving' : 'all';
  const detail = !!current && (opened || follow), title = !cases ? 'Transfers' : detail ? current.patient_code ?? 'Transfer' : open.length ? `${open.length} ${WORDS[side].count}` : 'No transfer running';
  return (
    <>
      {error && <p className="banner" role="alert">{error}{cases && ' Showing the last update.'}</p>}
      {!error && cases && !live && <p className="banner" role="status">Live updates are reconnecting. The list still refreshes every 15 seconds.</p>}
      {keyed && <TrafficKey traffic={parts} simulated={seen.some(w => w.traffic?.simulated)} />}
      {turns && <TurnBanner staff steps={way.steps} driven={drivenOn(way.line, at(place))} whole={lineLength(way.line) * 1000} />}
      <Cols title={title} data-show={detail ? 'case' : 'list'} data-follow={follow ? 'yes' : undefined}>
        {!follow && <ListPanel side={side} cases={cases ? found : null} total={open.length} current={current?.id} error={error} updated={updated} live={live} fleet={role === 'ambulance_service' ? fleet : null} onPick={c => { if (c.id === current?.id && c.position) map.focus(at(c.position), 14.5); pick(c.id); }} onFollow={ready ? () => setFollow(true) : undefined} />}
        {current && <CasePanel key={current.id} c={current} role={role} follow={follow} onBack={() => { setOpened(false); setFollow(false); }} onFollow={ready ? () => setFollow(true) : undefined} onChange={replace} />}
        <Zoom />
      </Cols>
      {!follow && open.length > 0 && <NextHour cases={open} current={current?.id} onPick={pick} />}
    </>
  );
}

function hospitalsOf(open: Case[], current?: Case): Spot[] {
  const all = new Map(open.flatMap(c => [c.sending_hospital, c.receiving_hospital]).filter(h => !!h).map(h => [h.id, h]));
  return [...all.values()].map(h => ({ id: h.id, name: h.name, at: at(h), tone: h.id === current?.sending_hospital?.id ? 'from' : h.id === current?.receiving_hospital?.id ? 'to' : 'plain' }));
}
function tripOf(c: Case, on: boolean, way?: { line: LngLat[]; traffic: { parts: CityTrip['traffic'] } | null }): CityTrip {
  const id = c.ambulance!.id, toPickup = !c.driver_step || ['accepted', 'started'].includes(c.driver_step), old = !!c.position?.stale;
  return {
    id: c.id, line: way?.line ?? [], traffic: way?.traffic?.parts, at: c.position ? at(c.position) : null, to: at(toPickup ? c.sending_hospital! : c.receiving_hospital!),
    label: `${id}, ${c.patient_code}${old ? ', old position' : ''}`, on, urgent: c.priority === 'critical', old,
    big: arrived(c) ? 'Here' : minutesOf(c) ?? id, small: old ? `${id}, old position` : arrived(c) || !c.eta ? id : `${id}, ${km(c.eta.distance_m)}`,
  };
}
const freeTrip = (id: string, p: LngLat, state: string): CityTrip => ({ id: `free-${id}`, line: [], at: p, to: p, label: `${id}, free, ${state}`, on: false, urgent: false, small: `${id}, free` });
