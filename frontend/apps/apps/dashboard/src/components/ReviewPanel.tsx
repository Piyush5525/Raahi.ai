import { CATEGORY_LABEL, clock, ConflictError, errorText, ROAD_STATUSES, STATUS_LABEL, timeAgo, VEHICLE_LABEL, type Incident, type RoadStatus, type VehicleClass } from '@raahi/shared';
import { useState } from 'react';
import { api } from '../config';
import { Dialog } from './Dialog';
import { Icon, StatusChip } from './icons';

const REASONS = ['Authority confirmed', 'Seen on camera', 'Officer at the scene', 'Matching driver reports', 'Evidence conflicts'];
const EFFECT: Record<RoadStatus, string> = { open: 'Drivers approaching this road keep their route.', partial: 'Drivers approaching this road can choose a faster route.', closed: 'Drivers approaching this road will be rerouted automatically.', uncertain: 'Drivers will hear a warning marked as unconfirmed.' };
interface Props { incident: Incident; deciding: boolean; setDeciding(v: boolean): void; onSaved(i: Incident, message: string): void; onConflict(message: string): void }

export function ReviewPanel(p: Props) { return p.deciding ? <DecideForm {...p} /> : <EvidenceView {...p} />; }

function EvidenceView({ incident: i, setDeciding, onSaved }: Props) {
  const [error, setError] = useState('');
  const ask = async () => { try { onSaved(await api.requestEvidence(i.id), 'Evidence requested'); } catch (e) { setError(errorText(e)); } };
  const overdue = i.status === 'closed' && i.decisions[0] && Date.now() - Date.parse(i.decisions[0].at) > 3600000;
  return <>
    <StatusChip status={i.status} />
    <div><h2>{i.id}</h2><p>{i.junction}<br />{i.direction}, towards {i.towards}</p></div>
    {overdue && <p className="st closed">Review overdue</p>}
    <dl className="facts"><dt>Type</dt><dd>{CATEGORY_LABEL[i.category]}</dd><dt>Applies to</dt><dd>{VEHICLE_LABEL[i.vehicleClass]}</dd><dt>Lanes blocked</dt><dd>{i.status === 'uncertain' ? 'Not confirmed' : `${i.blockedLanes.filter(Boolean).length} of ${i.blockedLanes.length}`}</dd><dt>Video</dt><dd>{{ live: 'Available', offline: 'Unavailable. Using reports', none: 'No camera here' }[i.cctv]}</dd></dl>
    <h3>Evidence</h3>
    <ul className="line">{[...i.evidence].sort((a, b) => b.at.localeCompare(a.at)).map((e, n) => <li key={n}><time dateTime={e.at}>{clock(e.at)}</time><span><b>{e.source}</b>, {timeAgo(e.at)}<small>{e.text}</small></span></li>)}</ul>
    {i.decisions.length > 0 && <><h3>Decisions</h3><ul className="line">{i.decisions.map((d, n) => <li key={n}><time dateTime={d.at}>{clock(d.at)}</time><span><b>{d.reviewer}</b><small>{d.text}</small></span></li>)}</ul></>}
    {error && <p className="err" role="alert">{error}</p>}
    <button className="plain" onClick={() => void ask()}>Request evidence</button>
    <button className="main" onClick={() => setDeciding(true)}>Review decision</button>
  </>;
}

function DecideForm({ incident: i, setDeciding, onSaved, onConflict }: Props) {
  /* The version is fixed when the form opens, so a newer decision by someone else is caught. */
  const [opened] = useState(i), [status, setStatus] = useState<RoadStatus>(i.status), [lanes, setLanes] = useState(i.blockedLanes), [vehicle, setVehicle] = useState<VehicleClass>(i.vehicleClass);
  const [reason, setReason] = useState(''), [fresh, setFresh] = useState(false), [error, setError] = useState(''), [confirm, setConfirm] = useState(false), [busy, setBusy] = useState(false);
  const blocked = lanes.filter(Boolean).length, reopening = opened.status === 'closed' && status === 'open';
  const choose = (s: RoadStatus) => { setStatus(s); setError(''); setLanes(lanes.map((_, n) => s === 'closed' || (s === 'partial' && n === 0))); };
  const check = () => {
    const bad = !reason ? 'Choose a reason.' : status === 'partial' && (blocked === 0 || blocked === lanes.length) ? 'Partial needs at least one blocked lane and one moving lane.' : reopening && !fresh ? 'Reopening needs new confirmation. Tick the box once you have it.' : '';
    setError(bad); if (!bad) setConfirm(true);
  };
  const publish = async () => {
    setBusy(true);
    try { onSaved(await api.publishStatus(i.id, { status, vehicleClass: vehicle, blockedLanes: lanes, reason, expectedVersion: opened.version, freshConfirmation: fresh }), `${i.id} published as ${STATUS_LABEL[status]}`); }
    catch (e) { setConfirm(false); if (e instanceof ConflictError) onConflict(e.message); else setError(errorText(e)); }
    finally { setBusy(false); }
  };
  return <>
    <div><h2>Decide {i.id}</h2><p>{i.junction}, {i.direction.toLowerCase()}, towards {i.towards}</p></div>
    <fieldset><legend>Road status</legend><div className="statuses">{ROAD_STATUSES.map(s => <button key={s} className={s} aria-pressed={status === s} onClick={() => choose(s)}><Icon name={s} />{STATUS_LABEL[s]}</button>)}</div></fieldset>
    {status === 'partial' && <fieldset><legend>Blocked lanes</legend><div className="lanes">{lanes.map((b, n) => <button key={n} aria-pressed={b} onClick={() => setLanes(lanes.map((x, m) => (m === n ? !x : x)))}>Lane {n + 1}<br />{b ? 'Blocked' : 'Moving'}</button>)}</div></fieldset>}
    <label>Vehicles affected<select value={vehicle} onChange={e => setVehicle(e.target.value as VehicleClass)}>{Object.entries(VEHICLE_LABEL).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
    <label>Reason<select value={reason} onChange={e => setReason(e.target.value)}><option value="">Choose a reason</option>{REASONS.map(r => <option key={r}>{r}</option>)}</select></label>
    {reopening && <label className="tick"><input type="checkbox" checked={fresh} onChange={e => setFresh(e.target.checked)} />I have new confirmation that the road is open</label>}
    {error && <p className="err" role="alert">{error}</p>}
    <button className="main" onClick={check}>Check and publish</button><button className="link" onClick={() => setDeciding(false)}>Cancel</button>
    {confirm && <Dialog title="Publish this decision?" onClose={() => setConfirm(false)}>
      <StatusChip status={status} />
      <dl className="facts"><dt>Incident</dt><dd>{i.id}</dd><dt>Road</dt><dd>{i.road} at {i.junction}</dd><dt>Direction</dt><dd>{i.direction}, towards {i.towards}</dd><dt>Vehicles</dt><dd>{VEHICLE_LABEL[vehicle]}</dd><dt>Lanes blocked</dt><dd>{blocked} of {lanes.length}</dd><dt>Reason</dt><dd>{reason}</dd></dl>
      <p>{EFFECT[status]}</p>
      <div className="two"><button className="plain" onClick={() => setConfirm(false)}>Go back</button><button className="main" disabled={busy} onClick={() => void publish()}>{busy ? 'Publishing' : 'Publish'}</button></div>
    </Dialog>}
  </>;
}
