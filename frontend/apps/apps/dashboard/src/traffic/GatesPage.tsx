import { ConflictError, errorText, type GateRow, type LngLat } from '@raahi/shared';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Icon } from '../components/icons';
import { useShell } from '../components/shell';
import { Cols, time, usePoll, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import './traffic.css';

const STATE = { open: ['Marked open', 'open'], locked: ['Marked locked', 'closed'], none: ['Not checked', 'uncertain'] } as const;
const stateOf = (g: GateRow) => STATE[g.mark ?? 'none'];
const at = (g: GateRow): LngLat => [g.lon, g.lat];

/** Mapped gates that a route may pass. Whether one is open is known only after somebody has said so. */
export function GatesPage() {
  const { query, setQuery } = useShell(), { map } = useMap(), [asked, setAsked] = useState(''), [chosen, setChosen] = useState(''), [opened, setOpened] = useState(false);
  useEffect(() => { const t = setTimeout(() => setAsked(query.trim()), 350); return () => clearTimeout(t); }, [query]);
  const { data, setData, error, again } = usePoll(() => server.gates(asked), 15000, [asked]);
  const list = data ?? [], current = list.find(g => g.id === chosen);
  const pick = useCallback((g: GateRow) => { setChosen(g.id); setOpened(true); map.focus(at(g), 16); }, [map]);
  useScene(useMemo(() => ({
    incidents: list.map(g => ({ id: g.id, path: [at(g), at(g)], status: stateOf(g)[1], road: g.label, needsReview: g.on_route && !g.mark })), selected: chosen,
    onPick: (what: string, id: string) => { const g = what === 'incident' && list.find(x => x.id === id); if (g) { setChosen(g.id); setOpened(true); } },
  }), [data, chosen]));
  useEffect(() => { if (list.length && !opened) map.fit(list.map(at)); }, [asked, !!data]);
  const detail = !!current && opened;
  return (
    <>
      {error && <p className="banner" role="alert">{error}{data && ' The list may be out of date.'}</p>}
      <Cols title={detail ? 'Gate' : 'Gates'} data-show={detail ? 'case' : 'list'}>
        <aside className="side left glass-panel in-l" aria-label="Gates">
          <h2>Gates</h2>
          <p className="quiet">A locked gate is left out of RAAHI’s own routes. A gate that nobody has checked gives a warning.</p>
          <label className="seek"><span className="vh">Find a gate</span><Icon name="search" /><input type="search" placeholder="Road or place, for example Sohna" value={query} onChange={e => setQuery(e.target.value)} /></label>
          {!data && !error && <p role="status">Loading</p>}
          <div className="trips">{list.map(g => <Row key={g.id} g={g} on={g.id === chosen} onPick={() => pick(g)} />)}</div>
          {data && !list.length && <p>{asked ? 'No mapped gate has these words.' : 'No gate has been checked yet. Find one by its road.'}</p>}
          {asked && list.length >= 50 && <p className="quiet">Only the first 50 are shown. Write more of the name.</p>}
        </aside>
        {current && (
          <aside className="side right fit glass-panel in-r" key={current.id} aria-label="Gate">
            <Gate g={current} onBack={() => setOpened(false)} onChange={g => { setData(l => l && l.map(x => (x.id === g.id ? g : x))); void again(); }} onStale={() => void again()} />
          </aside>
        )}
        <Zoom />
      </Cols>
    </>
  );
}

function Row({ g, on, onPick }: { g: GateRow; on: boolean; onPick(): void }) {
  const [text, look] = stateOf(g);
  return (
    <button className="sub report" aria-pressed={on} onClick={onPick}>
      <span className={`st ${look} gatesign`}><Icon name="gate" /></span>
      <span>
        <b>{g.label}</b>
        <span className="quiet">{text}{g.restricted && ', private or restricted road'}</span>
        {g.on_route && <span className="todo">A drive will pass it</span>}
      </span>
    </button>
  );
}

interface GateProps { g: GateRow; onBack(): void; onChange(g: GateRow): void; onStale(): void }
function Gate({ g, onBack, onChange, onStale }: GateProps) {
  const toast = useToast(), [state, setState] = useState<'open' | 'locked' | ''>(''), [reason, setReason] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [text, look] = stateOf(g);
  const save = async () => {
    if (!state) return setError('Choose open or locked.');
    if (!reason.trim()) return setError('Write how you know it.');
    setBusy(true); setError('');
    try {
      onChange(await server.markGate(g.id, { state, reason: reason.trim(), expected_version: g.version }));
      toast(state === 'open' ? 'The gate is marked open' : 'The gate is marked locked. Routes go around it.');
      setState(''); setReason('');
    } catch (e) {
      if (e instanceof ConflictError) { onStale(); setError('Somebody else changed this gate a moment ago. Look at the history, then decide again.'); } else setError(errorText(e));
    } finally { setBusy(false); }
  };
  return (
    <>
      <button className="backrow" onClick={onBack}><Icon name="back" />All gates</button>
      <header className="spot"><span className={`st ${look} gatesign`}><Icon name="gate" /></span><div><h2>{g.label}</h2><b className={`word ${look}`}>{text}</b></div></header>
      <dl className="facts"><dt>Road</dt><dd>{g.road}</dd>{g.tagged_locked && <><dt>On the map</dt><dd>Drawn as locked by a map volunteer</dd></>}{g.restricted && <><dt>Access</dt><dd>Private or restricted road</dd></>}<dt>A drive will pass</dt><dd>{g.on_route ? 'Yes' : 'None now'}</dd></dl>
      <fieldset>
        <legend>What is it now?</legend>
        <div className="statuses">{(['open', 'locked'] as const).map(s => <button key={s} className={STATE[s][1]} aria-pressed={state === s} onClick={() => { setState(s); setError(''); }}><Icon name={s === 'open' ? 'open' : 'closed'} />{s === 'open' ? 'Open' : 'Locked'}</button>)}</div>
      </fieldset>
      <label>How do you know?<input maxLength={280} placeholder="For example: guard confirmed by phone" value={reason} onChange={e => { setReason(e.target.value); setError(''); }} /></label>
      {error && <p className="err" role="alert">{error}</p>}
      <button className="main" disabled={busy} onClick={() => void save()}>{busy ? 'Saving' : 'Save'}</button>
      <section className="part">
        <h2>History</h2>
        {g.audit.length ? <ul className="line">{[...g.audit].reverse().map((a, n) => <li key={n}><time dateTime={a.at}>{time(a.at)}</time><span><b>{a.actor}</b>: {a.action}<small>{a.reason}</small></span></li>)}</ul> : <p className="quiet">Nobody has checked this gate.</p>}
      </section>
    </>
  );
}
