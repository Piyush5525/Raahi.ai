import type { MapGate } from '@raahi/shared';
import { Icon } from '../components/icons';
import { fill, useWords } from '../language/driver';
import { gateWords, minuteWords } from '../language/way';
import type { RouteChange } from './guide';
import './driver.css';

/** What is wrong right now, the most urgent first. */
export function Warnings({ wrong, lost, gates }: { wrong: boolean; lost: boolean; gates: MapGate[] }) {
  const { t, lang } = useWords();
  return (
    <>
      {wrong && <p className="warnbox bad" role="alert" data-warning="wrong-way"><Icon name="closed" /><b>{t.wrongWay}</b></p>}
      {lost && <p className="warnbox" role="alert" data-warning="gps"><Icon name="partial" /><b>{t.gpsLost}</b></p>}
      {gates.length > 0 && (
        <details className="warnbox" data-warning="gate">
          <summary><Icon name="partial" /><b>{t.gate}</b></summary>
          <p>{t.gates}: {gates.length}</p>
          <ul>{gates.slice(0, 6).map(g => <li key={g.id}>{gateWords(g.label, lang)}{g.mark === 'locked' && ` (${lang === 'hi' ? 'बंद बताया गया' : 'marked locked'})`}</li>)}</ul>
        </details>
      )}
    </>
  );
}

/** The way has changed: both times, and the way back to the old one. */
export function RouteNews({ change, kept, onKeep, onNew }: { change: RouteChange | null; kept: boolean; onKeep(): void; onNew(): void }) {
  const { t } = useWords();
  return (
    <div className="warnbox news" role="status" data-warning="route-changed">
      <p><Icon name="route" /><b>{kept ? t.keptOld : t.routeNew}</b></p>
      {change?.oldMin && change.newMin ? <p>{fill(t.bothTimes, { a: minuteWords(t, change.oldMin * 60), b: minuteWords(t, change.newMin * 60) })} ({t.estimate})</p> : null}
      {change?.why && <p>{change.why === 'closed' ? t.oldShut : t.oldLeft}</p>}
      <div className="two">
        {change?.canKeep && !kept && <button className="plain" onClick={onKeep}>{t.keepOld}</button>}
        <button className="main" onClick={onNew}>{t.takeNew}</button>
      </div>
    </div>
  );
}
