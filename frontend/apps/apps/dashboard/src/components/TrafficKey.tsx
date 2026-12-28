import { AHEAD_COLOR, AHEAD_LABEL, type AheadLevel, type AheadPart } from '../model/ahead';

const ORDER: AheadLevel[] = ['clear', 'slow', 'heavy', 'unknown'];

/** Explains the colours of the route in words. Lists only the levels that are on the route now. */
export function TrafficKey({ traffic, simulated }: { traffic?: AheadPart[]; simulated?: boolean }) {
  const used = ORDER.filter(l => (traffic?.length ? traffic.some(t => t.level === l) : l === 'unknown'));
  return (
    <div className="traffickey" role="group" aria-label="Traffic on the way">
      <b>Traffic ahead</b>
      {used.map(l => <span key={l}><i style={{ background: AHEAD_COLOR[l] }} />{AHEAD_LABEL[l]}</span>)}
      {simulated && <em>SIMULATED</em>}
    </div>
  );
}
