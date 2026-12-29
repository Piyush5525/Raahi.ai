import { type LngLat, locateOnLine, type TurnStep } from '@raahi/shared';
import { useEffect, useRef, useState } from 'react';
import { useToast } from '../components/ui';
import { server } from '../config';
import type { Way } from '../hospital/care';
import { fill, useWords } from '../language/driver';
import { farWords, minuteWords, turnWords } from '../language/way';
import { say } from '../language/voice';

/** A turn is spoken once, when it is this near. */
const NEAR_M = 200;
/** Says the next turn. `key` names the way: after a change of the way its turns are spoken anew. */
export function useSpokenTurns(steps: TurnStep[], driven: number, key: string, on: boolean) {
  const { t } = useWords(), told = useRef<{ key: string; turn: string; road: string; m: number }[]>([]);
  const next = on ? steps.find(s => s.m > driven + 8 && s.m - driven <= NEAR_M) : undefined;
  useEffect(() => {
    // the server measures anew each time, so the same turn may lie some metres further or nearer
    if (!next || told.current.some(x => x.key === key && x.turn === next.turn && x.road === next.road && Math.abs(x.m - next.m) < 60)) return;
    told.current.push({ key, turn: next.turn, road: next.road, m: next.m });
    say(`${fill(t.inM, { m: farWords(t, next.m - driven) })}, ${turnWords(t, next.turn, next.road)}.`);
  });
}
/** Says a warning once each time that it begins. */
export function useSpokenWarning(text: string, on: boolean, urgent = false) {
  useEffect(() => { if (on) say(text, urgent); }, [on]);
}

const OFF_KM = 0.045;
/** Which part of a line lies away from another one. */
const apart = (line: LngLat[], from: LngLat[]) => (line.length ? line.filter(p => locateOnLine(from, p).offKm > OFF_KM).length / line.length : 0);

export interface RouteChange { old: Way; fresh: Way; oldMin: number | null; newMin: number | null; canKeep: boolean; /** Why it cannot be kept, when that is known. */ why: 'closed' | 'left' | null }
/**
 * The way on the screen of a driver. When the server changes it, the new one is shown at once and the old one is offered back for a while.
 * Keeping the old way changes only this screen. It is refused when a closure that an operator or the authority has verified lies on it, and it ends when the vehicle leaves it.
 */
export function useRoute(way: Way | undefined, at: LngLat | null, goal: string) {
  const { t } = useWords(), toast = useToast(), last = useRef<{ goal: string; way: Way } | null>(null), [change, setChange] = useState<RouteChange | null>(null), [kept, setKept] = useState<Way | null>(null);
  const closedOn = async (line: LngLat[]) => {
    const { obstructions } = await server.roadStatus();
    return obstructions.some(o => o.kind === 'closed' && o.sure && o.line.length > 0 && locateOnLine(line, [o.line[Math.floor(o.line.length / 2)][1], o.line[Math.floor(o.line.length / 2)][0]]).offKm < 0.02);
  };
  useEffect(() => {
    if (!way?.line.length) return;
    const was = last.current;
    last.current = { goal, way };
    if (!was || was.goal !== goal) { setChange(null); setKept(null); return; }
    if (apart(way.line, was.way.line) < 0.12) return;
    const onOld = !at || locateOnLine(was.way.line, at).offKm < 0.06;
    let over = false;
    // when the state of the roads cannot be asked for, the old way is not offered
    closedOn(was.way.line).catch(() => null).then(shut => {
      if (over) return;
      setChange({ old: was.way, fresh: way, oldMin: was.way.minutes, newMin: way.minutes, canKeep: shut === false && onOld, why: shut ? 'closed' : onOld ? null : 'left' });
      say(`${t.routeNew}${was.way.minutes && way.minutes ? ` ${fill(t.bothTimes, { a: minuteWords(t, was.way.minutes * 60), b: minuteWords(t, way.minutes * 60) })}` : ''}`);
    });
    return () => { over = true; };
  }, [way, goal]);
  // the old way is given up when the vehicle has left it, or when it is closed
  useEffect(() => {
    if (!kept) return;
    if (at && locateOnLine(kept.line, at).offKm > 0.08) { setKept(null); return; }
    const look = setInterval(() => void closedOn(kept.line).then(shut => { if (shut) { setKept(null); toast(t.oldShut); say(t.oldShut, true); } }).catch(() => {}), 15000);
    return () => clearInterval(look);
  }, [kept, at?.[0], at?.[1]]);
  return {
    shown: kept ?? way, other: kept ? way : change?.old, kept: !!kept, change,
    keep: () => { if (change) { setKept(change.old); setChange(null); say(t.keptOld); } },
    accept: () => { setKept(null); setChange(null); },
  };
}
