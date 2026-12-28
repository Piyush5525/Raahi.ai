import { clock, errorText, SIGNAL_LABEL, timeAgo, type Signal, type SignalMode } from '@raahi/shared';
import { useState } from 'react';
import { api } from '../config';
import { Dialog } from './Dialog';
import { usePoll } from './ui';

/** Not part of V1 and not in any menu. Kept for later. */
export function SignalsPage({ signals, onSaved }: { signals: Signal[]; onSaved(s: Signal, message: string): void }) {
  const [outage, setOutage] = useState<Signal | null>(null), [error, setError] = useState('');
  const save = async (s: Signal, mode: SignalMode, by?: string) => { setError(''); try { onSaved(await api.setSignal(s.id, mode, by), `${s.junction} set to ${SIGNAL_LABEL[mode]}`); } catch (e) { setError(errorText(e)); } setOutage(null); };
  return <div className="inner"><h2>Signal review</h2><p>Signal status is separate from road status. A dark or missing signal never closes a road.</p>{error && <p className="err" role="alert">{error}</p>}
    {signals.map(s => <div className="signal" key={s.id}><div><b>{s.junction}</b><br />Feed: {s.feedLive ? 'Live' : 'Offline'}<br /><span className="soft">Checked {timeAgo(s.checkedAt)}{s.confirmedBy && `. Confirmed by: ${s.confirmedBy}`}</span></div>
      <fieldset><legend>Signal mode</legend><div className="pick">{(Object.keys(SIGNAL_LABEL) as SignalMode[]).map(m => <button key={m} aria-pressed={s.mode === m} onClick={() => (m === 'outage' ? setOutage(s) : void save(s, m))}>{SIGNAL_LABEL[m]}</button>)}</div></fieldset></div>)}
    {outage && <Dialog title="Confirm the outage" onClose={() => setOutage(null)}><p>A missing feed alone cannot confirm a fault at {outage.junction}. Who confirmed it?</p>{['Officer at the junction', 'Traffic authority'].map(b => <button className="main" key={b} onClick={() => void save(outage, 'outage', b)}>{b}</button>)}<button className="plain" onClick={() => setOutage(null)}>Not confirmed yet</button></Dialog>}
  </div>;
}
/** Every decision on the road reports that the server still lists. */
export function ActivityLog() {
  const { data, error } = usePoll(() => api.listIncidents(), 15000, []), all = (data ?? []).flatMap(i => i.decisions.map(d => ({ i, d }))).sort((a, b) => b.d.at.localeCompare(a.d.at));
  return <div className="page card"><div className="inner"><h2>Activity log</h2><p>Every published decision, with who made it and when.</p>{error && <p className="err" role="alert">{error}</p>}<ul className="line">{all.map(({ i, d }, n) => <li key={n}><time dateTime={d.at}>{clock(d.at)}</time><span><b>{i.road}</b><small>{d.reviewer}: {d.text}</small></span></li>)}</ul>{data && !all.length && <p>No decisions yet.</p>}{!data && !error && <p role="status">Loading</p>}</div></div>;
}
