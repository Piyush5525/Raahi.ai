import type { TripAlert } from '@raahi/shared';
import { DRIVER, fill, type DriverWords } from './driver';
import type { Lang } from './store';

/** Turns, gates and warnings of a way, in the words of the driver. */
const isRotary = (name: string) => /^\s*(rotary|roundabout)\b/i.test(name);
/** "Rotary 14" means nothing to a driver: it is "the roundabout". */
export const roadName = (t: DriverWords, name: string) => (isRotary(name) ? t.theRoundabout : name === 'unnamed road' ? t.unnamed : name);

export function turnWords(t: DriverWords, turn: string, road: string): string {
  const [kind, side, exit] = turn.split(':');
  let verb = t.cont;
  if (kind === 'roundabout') {
    const nth = t.nth.split(',')[Number(exit) - 1];
    verb = nth ? fill(t.rbExit, { nth }) : side === 'left' ? t.rbLeft : side === 'right' ? t.rbRight : t.rbStraight;
  } else {
    verb = ({ left: t.left, right: t.right, 'slight left': t.slightLeft, 'slight right': t.slightRight, uturn: t.uturn } as Record<string, string>)[turn] ?? t.cont;
  }
  const name = road && roadName(t, road);
  return name ? fill(t.onto, { turn: verb, road: name }) : verb === t.cont ? t.straightOn : verb;
}

const round = (m: number) => (m < 100 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 50) * 50);
export const farWords = (t: DriverWords, m: number) => (round(m) < 1000 ? `${round(m)} ${t.metres}` : `${(m / 1000).toFixed(1)} ${t.kilometres}`);
export const minuteWords = (t: DriverWords, seconds: number) => `${Math.max(1, Math.round(seconds / 60))} ${t.min}`;

const SIDES: Record<string, string> = { north: 'उत्तर', 'north-east': 'उत्तर-पूर्व', east: 'पूर्व', 'south-east': 'दक्षिण-पूर्व', south: 'दक्षिण', 'south-west': 'दक्षिण-पश्चिम', west: 'पश्चिम', 'north-west': 'उत्तर-पश्चिम' };
/** The place of a gate as the server words it. Names of places and roads stay as they are on the map. */
export function gateWords(label: string, lang: Lang): string {
  if (lang !== 'hi') return label;
  const parts = label.match(/^(.*?) on (.*?)(?:, near (.*?)(?: \((\d+) m ([a-z-]+) of it\))?|, no named place within (\d+) m)?$/);
  if (!parts) return label;
  const [, name, road, place, metres, side, none] = parts;
  const where = `${road === 'an unnamed road' ? DRIVER.hi.unnamed : road} पर ${name.replace(/^Gate(?= \(|$)/, 'गेट')}`;
  if (none) return `${where}, ${none} मीटर के भीतर कोई नामित जगह नहीं`;
  return place ? `${where}, ${place} के पास${metres ? ` (वहाँ से ${metres} मीटर ${SIDES[side] ?? side})` : ''}` : where;
}

const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
/** One warning of a guided drive as one or two short sentences. */
export function alertWords(t: DriverWords, lang: Lang, a: TripAlert, savingS = 0): string {
  const road = a.road ? roadName(t, a.road) : '', basis = a.last_known ? ` ${t.lastKnown}` : '';
  const span = (s: number) => { const n = Math.max(1, Math.round(Math.abs(s) / 60)); return n === 1 ? t.one : fill(t.many, { n }); };
  switch (a.kind) {
    case 'route_changed': {
      if (a.kept) return t.keptOld + basis;
      if (!a.cause) return t.routeNew + basis;
      if (a.cause === 'closed' || a.cause === 'locked_gate') {
        const why = a.cause === 'locked_gate' ? fill(t.isLocked, { road: gateWords(a.road ?? '', lang) }) : fill(t.closedAhead, { road: road || t.aRoad });
        const more = a.delta_s ?? null; // nothing is said about the time when it is not known
        const cost = more === null ? t.newOnly : Math.round(more / 60) === 0 ? t.newSame : fill(t.newRoute, { d: fill(more > 0 ? t.longer : t.shorter, { n: span(more) }) });
        return `${capital(why)} ${cost}${basis}`;
      }
      const why = a.cause === 'traffic' ? t.heavyAhead : a.cause === 'accident' ? t.accidentAhead : a.cause === 'faster' ? t.faster : t.problemAhead;
      // the saving is the difference of the two times as they are shown under the sentence
      return `${why} ${fill(t.saves, { n: span((Math.round((a.old_s ?? 0) / 60) - Math.round((a.new_s ?? 0) / 60)) * 60) })}${basis}`;
    }
    case 'fastest': return a.cause === 'traffic' ? t.stillTraffic : t.stillAccident;
    case 'no_route': return a.wrong_way ? t.wrongWay : a.locked_gate ? t.lockedGate : a.withdrawn ? t.withdrawn : t.noRoute;
    case 'warning': {
      const line = fill(a.confirmed ? t.confirmed : t.reported, { what: t.what[a.type ?? 'other'] ?? t.what.other, road: road || t.unnamed });
      return a.confirmed && a.assumed_delay_s ? `${line} ${fill(t.assumed, { n: span(a.assumed_delay_s) })}` : line;
    }
    case 'partial': return fill(t.partial, { road: road || t.unnamed });
    case 'gate': return t.gate;
    case 'offer': return fill(t.offer, { min: Math.max(1, Math.round(savingS / 60)) });
    default: return '';
  }
}
/** Both times behind a decision. */
export const timesOf = (t: DriverWords, a: { kind?: string; old_s?: number; new_s?: number }) =>
  a.old_s === undefined || a.new_s === undefined ? '' : a.kind === 'fastest' ? fill(t.thisTime, { a: minuteWords(t, a.new_s) }) : fill(t.bothTimes, { a: minuteWords(t, a.old_s), b: minuteWords(t, a.new_s) });
