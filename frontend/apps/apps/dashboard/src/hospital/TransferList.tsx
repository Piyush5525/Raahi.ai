import { useState, type ReactNode } from 'react';
import { time } from '../components/ui';
import { running, useCases, type Case } from './care';
import { chosenKey } from './live/TransfersPage';
import { Status, Urgent } from './parts';
import './hospital.css';

/** Every transfer of this person, also the finished ones. */
export function TransferList({ role }: { role: string }) {
  const { cases, error } = useCases(), [q, setQ] = useState(''), [only, setOnly] = useState<'all' | 'running' | 'over'>('all');
  const rows = (cases ?? []).filter(c => (only === 'all' || running(c) === (only === 'running')) && `${c.patient_code} ${c.sending_hospital?.name} ${c.receiving_hospital?.name} ${c.ambulance?.id ?? ''}`.toLowerCase().includes(q.trim().toLowerCase()));
  const open = (c: Case) => { try { sessionStorage.setItem(chosenKey, c.id); } catch { /* private window */ } location.hash = '/transfers'; };
  const cell = (label: string, v: ReactNode) => <td data-label={label}>{v}</td>;
  return <div className="page card"><div className="inner"><div className="inrow"><h2>Transfers</h2>{role === 'sending_hospital' && <button className="main" onClick={() => { location.hash = '/send'; }}>Send a patient</button>}</div><p className="soft">Patients are shown by code, never by name.</p>
    <div className="find"><label>Find a transfer<input type="search" placeholder="Code, hospital or ambulance" value={q} onChange={e => setQ(e.target.value)} /></label><div className="pick">{([['all', 'All'], ['running', 'Running'], ['over', 'Finished']] as const).map(([v, t]) => <button key={v} aria-pressed={only === v} onClick={() => setOnly(v)}>{t}</button>)}</div></div>
    {error && <p className="err" role="alert">{error}</p>}
    {rows.length > 0 && <div className="tablebox"><table><thead><tr><th>Patient code</th><th>Urgency</th><th>From</th><th>To</th><th>Status</th><th>Started</th><th><span className="vh">Open</span></th></tr></thead><tbody>{rows.map(c => <tr key={c.id}>{cell('Code', <b>{c.patient_code}</b>)}{cell('Urgency', <Urgent c={c} />)}{cell('From', c.sending_hospital?.name)}{cell('To', c.receiving_hospital?.name)}{cell('Status', <Status c={c} />)}{cell('Started', time(c.created_at))}{cell('', running(c) && <button className="plain" aria-label={`Open ${c.patient_code}`} onClick={() => open(c)}>Open</button>)}</tr>)}</tbody></table></div>}
    {cases && !rows.length && <p className="empty">{cases.length ? 'No transfer matches.' : role === 'sending_hospital' ? 'No transfers yet. Choose “Send a patient” to start one.' : role === 'receiving_hospital' ? 'No transfers yet. Requests from other hospitals appear here.' : 'No transfers yet. They appear when a hospital sends a patient.'}</p>}{!cases && !error && <p role="status">Loading</p>}</div></div>;
}
