import { CATEGORY_LABEL, clock, ConflictError, errorText, ROAD_STATUSES, STATUS_LABEL, timeAgo, type Incident, type ReportStage, type RoadStatus } from '@raahi/shared';
import { useState } from 'react';
import { api } from '../config';
import { Dialog } from './Dialog';
import { Icon, StageChip, StatusChip } from './icons';

const REASONS = ['Authority confirmed', 'Officer at the scene', 'Matching driver reports', 'Called someone at the place', 'Evidence conflicts'];
const EFFECT: Record<RoadStatus, string> = { open: 'Vehicles can pass. Drivers keep their route.', partial: 'Drivers hear a warning. Their route stays.', closed: 'This direction is left out of every route. Drivers who would pass here get another way.', uncertain: 'Drivers hear a warning marked as unconfirmed. Their route stays.' };
interface Props { incident: Incident; deciding: boolean; setDeciding(v: boolean): void; onSaved(i: Incident, message: string): void; onConflict(message: string): void }
const where = (i: Incident) => <>{i.junction !== i.road && <>{i.junction}<br /></>}{i.direction}{i.towards && `, towards ${i.towards}`}</>;

/** What the stage means for the routes, in one line. */
const MEANS: Record<ReportStage, string> = { unverified: 'Nobody has checked it. It changes no route.', disagree: 'The reports contradict each other. Check before you decide.', uncertain: 'Checked, but still not certain. Drivers get a warning.', open: 'Checked: vehicles can pass.', partial: 'Vehicles can pass with care. Routes stay.', closed: 'RAAHI’s own routes go around it until it is reopened.', reopened: 'It was closed and is open again.', over: 'Old or withdrawn. It has no effect.' };
export function ReviewPanel(p: Props) { return p.deciding ? <DecideForm {...p} /> : <EvidenceView {...p} />; }

function EvidenceView({ incident: i, setDeciding, onSaved }: Props) {
  const [error, setError] = useState('');
  const ask = async () => { try { onSaved(await api.requestEvidence(i.id), 'Evidence requested'); } catch (e) { setError(errorText(e)); } };
  const overdue = i.status === 'closed' && i.decisions[0] && Date.now() - Date.parse(i.decisions[0].at) > 3600000;
  return <>
    {i.stage ? <StageChip stage={i.stage} /> : <StatusChip status={i.status} />}
    <div><h2>{i.road}</h2><p>{where(i)}</p></div>{i.stage && <p className="soft small">{MEANS[i.stage]}</p>}
    {overdue && <p className="st closed">Closed for over an hour. Check it again.</p>}{i.conflict && <p className="note">New reports do not agree with the decision.</p>}
    <dl className="facts"><dt>Type</dt><dd>{CATEGORY_LABEL[i.category]}</dd><dt>Reports</dt><dd>{i.evidence.length}</dd></dl>
    <h3>Evidence</h3>
    <ul className="line">{[...i.evidence].sort((a, b) => b.at.localeCompare(a.at)).map((e, n) => <li key={n}><time dateTime={e.at}>{clock(e.at)}</time><span><b>{e.source}</b>, {timeAgo(e.at)}<small>{e.text}</small></span></li>)}</ul>
    {i.decisions.length > 0 && <><h3>Decisions</h3><ul className="line">{i.decisions.map((d, n) => <li key={n}><time dateTime={d.at}>{clock(d.at)}</time><span><b>{d.reviewer}</b><small>{d.text}</small></span></li>)}</ul></>}
    {error && <p className="err" role="alert">{error}</p>}
    <button className="plain" onClick={() => void ask()}>Ask for more evidence</button>
    <button className="main" onClick={() => setDeciding(true)}>{i.stage === 'unverified' || i.stage === 'disagree' ? 'Verify and decide' : 'Change the decision'}</button>
  </>;
}

function DecideForm({ incident: i, setDeciding, onSaved, onConflict }: Props) {
  /* The version is fixed when the form opens, so a newer decision by someone else is caught. */
  const [opened] = useState(i), all = opened.choices ?? [], [status, setStatus] = useState<RoadStatus>(i.status), [road, setRoad] = useState(opened.chosen?.road ?? (all.length === 1 ? all[0].road : '')), [way, setWay] = useState(opened.chosen?.way ?? '');
  const [reason, setReason] = useState(''), [note, setNote] = useState(''), [fresh, setFresh] = useState(false), [error, setError] = useState(''), [confirm, setConfirm] = useState(false), [busy, setBusy] = useState(false);
  const reopening = opened.status === 'closed' && status === 'open', needsRoad = status === 'closed' || status === 'partial', ways = all.find(c => c.road === road)?.ways ?? [], chosen = ways.find(w => w.key === way);
  const check = () => {
    const bad = needsRoad && !chosen ? 'Choose the road and the direction.' : !reason ? 'Choose a reason.' : reopening && !fresh ? 'Reopening needs new confirmation. Tick the box once you have it.' : '';
    setError(bad); if (!bad) setConfirm(true);
  };
  const publish = async () => {
    setBusy(true);
    try { onSaved(await api.publishStatus(i.id, { status, vehicleClass: 'all', blockedLanes: [], reason: note.trim() ? `${reason}. ${note.trim()}` : reason, expectedVersion: opened.version, freshConfirmation: fresh, ...(needsRoad ? { road, way } : {}) }), `${needsRoad ? road : i.road} published as ${STATUS_LABEL[status].toLowerCase()}`); }
    catch (e) { setConfirm(false); if (e instanceof ConflictError) onConflict(e.message); else setError(errorText(e)); }
    finally { setBusy(false); }
  };
  return <>
    <div><h2>Decide</h2><p>{i.road}. {where(i)}</p></div>
    <fieldset><legend>Road status</legend><div className="statuses">{ROAD_STATUSES.map(s => <button key={s} className={s} aria-pressed={status === s} onClick={() => { setStatus(s); setError(''); }}><Icon name={s} />{STATUS_LABEL[s]}</button>)}</div></fieldset>
    {needsRoad && <><label>Road<select value={road} onChange={e => { setRoad(e.target.value); setWay(''); }}><option value="">Choose the road</option>{all.map(c => <option key={c.road}>{c.road}</option>)}</select></label>
      <label>Direction of travel<select value={way} disabled={!ways.length} onChange={e => setWay(e.target.value)}><option value="">Choose the direction</option>{ways.map(w => <option key={w.key} value={w.key}>{w.label}</option>)}</select></label></>}
    <label>Reason<select value={reason} onChange={e => setReason(e.target.value)}><option value="">Choose a reason</option>{REASONS.map(r => <option key={r}>{r}</option>)}</select></label>
    <label>Note. Optional<input maxLength={200} value={note} onChange={e => setNote(e.target.value)} /></label>
    {reopening && <label className="tick"><input type="checkbox" checked={fresh} onChange={e => setFresh(e.target.checked)} />I have new confirmation that the road is open</label>}
    {error && <p className="err" role="alert">{error}</p>}
    <button className="main" onClick={check}>Check and publish</button><button className="link" onClick={() => setDeciding(false)}>Cancel</button>
    {confirm && <Dialog title="Publish this decision?" onClose={() => setConfirm(false)}>
      <StatusChip status={status} />
      <dl className="facts"><dt>Road</dt><dd>{needsRoad ? road : i.road}</dd><dt>Direction</dt><dd>{needsRoad ? chosen?.label : i.direction}</dd><dt>Reason</dt><dd>{reason}</dd></dl>
      <p>{EFFECT[status]}</p>
      <div className="two"><button className="plain" onClick={() => setConfirm(false)}>Go back</button><button className="main" disabled={busy} onClick={() => void publish()}>{busy ? 'Publishing' : 'Publish'}</button></div>
    </Dialog>}
  </>;
}
