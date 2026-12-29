import { lineLength, locateOnLine, pointAt, type LngLat, type TurnStep } from '@raahi/shared';
import { fill, useWordsFor } from '../language/driver';
import { farWords, turnWords } from '../language/way';
import './directions.css';

const ARROW = {
  continue: 'M12 20V5M6 11l6-6 6 6',
  left: 'M18 20v-8a3 3 0 0 0-3-3H5M9.500 4.500 5 9l4.500 4.500',
  slight: 'M16 20v-6L7 5M7 11.500V5h6.500',
  uturn: 'M17 20V9A5 5 0 0 0 7 9v8M3.500 13.500 7 17l3.500-3.500',
  roundabout: 'M12 21v-5M12 16a4 4 0 1 1 4-4h5M18 9l3 3-3 3',
  goal: 'M6 21V4M6 5h12l-3 4 3 4H6',
};
type Arrow = keyof typeof ARROW;
const arrowOf = (turn: string): [Arrow, boolean] => {
  const right = turn.endsWith('right');
  if (turn.startsWith('roundabout')) return ['roundabout', false];
  if (turn === 'uturn') return ['uturn', false];
  if (turn.startsWith('slight')) return ['slight', right];
  return turn.endsWith('left') || right ? ['left', right] : ['continue', false];
};
function TurnArrow({ turn }: { turn: string }) {
  const [name, flip] = turn === 'goal' ? ['goal' as const, false] : arrowOf(turn);
  return <svg className="turnarrow" viewBox="0 0 24 24" aria-hidden="true"><path d={ARROW[name]} transform={flip ? 'matrix(-1 0 0 1 24 0)' : undefined} /></svg>;
}

/** "Turn left onto Sohna Road". The words of Google and Mapbox are used as they are. */
export function words(s: TurnStep): string {
  if (s.text) return s.text;
  const onto = s.road ? ` onto ${s.road}` : '';
  if (s.turn.startsWith('roundabout')) {
    const [, side, exit] = s.turn.split(':');
    return `At the roundabout, ${exit ? `take exit ${exit}` : side && side !== 'straight' ? `go ${side}` : 'go straight on'}${onto}`;
  }
  if (s.turn === 'uturn') return `Make a U-turn${onto}`;
  return s.turn === 'continue' ? `Continue${onto || ' straight on'}` : `Turn ${s.turn}${onto}`;
}
const round = (m: number) => (m < 100 ? Math.round(m / 10) * 10 : m < 1000 ? Math.round(m / 50) * 50 : 0);
/** Metres as a driver reads them: 20 m, 350 m, 1.2 km. */
export const far = (m: number) => (round(m) > 0 && round(m) < 1000 ? `${round(m)} m` : m < 100 ? '10 m' : `${(m / 1000).toFixed(1)} km`);

/** How many metres of a line lie behind this place. */
export const drivenOn = (line: LngLat[], at: LngLat | null) => (at && line.length > 1 ? locateOnLine(line, at).km * 1000 : 0);

/** The next turn in large letters. `driven` and `whole`: metres from the start of the way. */
export function TurnBanner({ steps, driven, whole, simulated, staff }: { steps: TurnStep[]; driven: number; whole: number; simulated?: boolean; /** Staff read English, whatever language this device speaks. */ staff?: boolean }) {
  const { t, lang } = useWordsFor(simulated || staff ? 'staff' : 'driver'), left = steps.filter(s => s.m > driven - 5), [next, then] = left, goal = Math.max(0, whole - driven);
  const what = (s: TurnStep) => (lang === 'en' ? words(s) : s.text || turnWords(t, s.turn, s.road));
  const wait = next ? next.m - driven : goal;
  return (
    <section className="turnbar" aria-label={simulated ? 'Next turn of the simulated ambulance' : t.nextTurn} data-turn={next?.turn ?? 'goal'}>
      <TurnArrow turn={next?.turn ?? 'goal'} />
      <div>
        <b>{next && wait < 15 ? t.atOnce : !next && goal < 30 ? t.arriving : fill(t.inM, { m: lang === 'en' ? far(wait) : farWords(t, wait) })}</b>
        <span>{next ? what(next) : t.theHospital.replace(/^./, c => c.toUpperCase())}</span>
        {next && <small>{fill(t.then, { what: then ? what(then) : t.theHospital })}</small>}
      </div>
    </section>
  );
}

/** Every turn of a way. A tap shows it on the map. */
export function Directions({ steps, metres, line, onShow }: { steps: TurnStep[]; metres: number; line: LngLat[]; onShow(p: LngLat): void }) {
  if (!steps.length) return null;
  const all: TurnStep[] = [...steps, { m: metres, turn: 'goal', road: '', text: 'Arrive near the hospital' }], long = lineLength(line);
  const turns = steps.filter(s => s.turn !== 'continue').length;
  return (
    <details className="directions">
      <summary>Directions, {turns} {turns === 1 ? 'turn' : 'turns'}</summary>
      <ol>
        {all.map((s, n) => (
          <li key={n}>
            <button onClick={() => onShow(pointAt(line, metres ? (long * s.m) / metres : 0))}>
              <TurnArrow turn={s.turn} />
              <span>{words(s)}<small>After {far(s.m - (all[n - 1]?.m ?? 0))}</small></span>
            </button>
          </li>
        ))}
      </ol>
      <p className="soft small">From map data. Road signs always come first.</p>
    </details>
  );
}
