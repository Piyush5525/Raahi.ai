import { ConflictError, errorText, ROAD_STATUSES, STATUS_LABEL, type Incident, type RoadStatus } from '@raahi/shared';
import { useState } from 'react';
import { Dialog } from '../components/Dialog';
import { Icon, StatusChip } from '../components/icons';
import { api } from '../config';
import { EFFECT, placeOf } from './facts';

const REASONS = ['Authority confirmed', 'Officer at the scene', 'Matching driver reports', 'Called someone at the place', 'Evidence conflicts'];
interface Props { incident: Incident; onCancel(): void; onSaved(i: Incident, message: string): void; onConflict(message: string): void }

export function DecideForm({ incident: i, onCancel, onSaved, onConflict }: Props) {
  // the version is fixed when the form opens, so a newer decision by someone else is caught
  const [opened] = useState(i), all = opened.choices ?? [];
  const [status, setStatus] = useState<RoadStatus>(i.status), [road, setRoad] = useState(opened.chosen?.road ?? (all.length === 1 ? all[0].road : '')), [way, setWay] = useState(opened.chosen?.way ?? '');
  const [reason, setReason] = useState(''), [note, setNote] = useState(''), [fresh, setFresh] = useState(false);
  const [error, setError] = useState(''), [confirm, setConfirm] = useState(false), [busy, setBusy] = useState(false);
  const reopening = opened.status === 'closed' && status === 'open', needsRoad = status === 'closed' || status === 'partial';
  const ways = all.find(c => c.road === road)?.ways ?? [], chosen = ways.find(w => w.key === way);

  const check = () => {
    const bad = needsRoad && !chosen ? 'Choose the road and the direction.' : !reason ? 'Choose a reason.' : reopening && !fresh ? 'Reopening needs new confirmation. Tick the box once you have it.' : '';
    setError(bad);
    if (!bad) setConfirm(true);
  };
  const publish = async () => {
    setBusy(true);
    try {
      const saved = await api.publishStatus(i.id, {
        status, vehicleClass: 'all', blockedLanes: [], reason: note.trim() ? `${reason}. ${note.trim()}` : reason, expectedVersion: opened.version, freshConfirmation: fresh, ...(needsRoad ? { road, way } : {}),
      });
      onSaved(saved, `${needsRoad ? road : i.road} published as ${STATUS_LABEL[status].toLowerCase()}`);
    } catch (e) {
      setConfirm(false);
      if (e instanceof ConflictError) onConflict(e.message); else setError(errorText(e));
    } finally { setBusy(false); }
  };

  return (
    <>
      <div><h2 className="title">Decide status</h2><p className="quiet">{i.road}. {placeOf(i)}</p></div>
      <fieldset>
        <legend>Road status</legend>
        <div className="statuses">{ROAD_STATUSES.map(s => <button key={s} type="button" className={s} aria-pressed={status === s} onClick={() => { setStatus(s); setError(''); }}><Icon name={s} />{STATUS_LABEL[s]}</button>)}</div>
      </fieldset>
      {needsRoad && (
        <>
          <label>Road<select value={road} onChange={e => { setRoad(e.target.value); setWay(''); }}><option value="">Choose the road</option>{all.map(c => <option key={c.road}>{c.road}</option>)}</select></label>
          <label>Direction of travel<select value={way} disabled={!ways.length} onChange={e => setWay(e.target.value)}><option value="">Choose the direction</option>{ways.map(w => <option key={w.key} value={w.key}>{w.label}</option>)}</select></label>
        </>
      )}
      <label>Reason<select value={reason} onChange={e => setReason(e.target.value)}><option value="">Choose a reason</option>{REASONS.map(r => <option key={r}>{r}</option>)}</select></label>
      <label>Note. Optional<input maxLength={200} value={note} onChange={e => setNote(e.target.value)} /></label>
      {reopening && <label className="tick"><input type="checkbox" checked={fresh} onChange={e => setFresh(e.target.checked)} />I have new confirmation that the road is open</label>}
      <section className="sub heard"><h3>What drivers will hear</h3><p>{EFFECT[status]}</p></section>
      {error && <p className="err" role="alert">{error}</p>}
      <div className="acts"><button className="plain" onClick={onCancel}>Cancel</button><button className="main" onClick={check}>Check and publish</button></div>
      {confirm && (
        <Dialog title="Publish this decision?" onClose={() => setConfirm(false)}>
          <StatusChip status={status} />
          <dl className="facts"><dt>Road</dt><dd>{needsRoad ? road : i.road}</dd><dt>Direction</dt><dd>{needsRoad ? chosen?.label : i.direction}</dd><dt>Reason</dt><dd>{reason}</dd></dl>
          <p>{EFFECT[status]}</p>
          <div className="two"><button className="plain" onClick={() => setConfirm(false)}>Go back</button><button className="main" disabled={busy} onClick={() => void publish()}>{busy ? 'Publishing' : 'Publish'}</button></div>
        </Dialog>
      )}
    </>
  );
}
