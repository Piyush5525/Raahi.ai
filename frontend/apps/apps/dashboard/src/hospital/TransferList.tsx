import { useState } from 'react';
import { Icon } from '../components/icons';
import { AmbulancePicture } from '../components/shell';
import { running, useCases, type Case } from './care';
import { chosenKey } from './live/TransfersPage';
import { AverageTimes } from './AverageTimes';
import { CaseRecord } from './CaseRecord';
import { ArrivesNext, NeedsYou } from './PatientCards';
import { PatientTable } from './PatientTable';
import './hospital.css';

type Which = 'all' | 'running' | 'over';
const FILTERS: [Which, string][] = [['all', 'All'], ['running', 'Running'], ['over', 'Finished']];
const NOTHING: Record<string, string> = {
  sending_hospital: 'No transfers yet. Choose “Add a patient” to start one.',
  receiving_hospital: 'No transfers yet. Requests from other hospitals appear here.',
};
const words = (c: Case) => `${c.patient_code} ${c.sending_hospital?.name} ${c.receiving_hospital?.name} ${c.ambulance?.id ?? ''}`.toLowerCase();

/** Every transfer of this person, also the finished ones. */
export function TransferList({ role }: { role: string }) {
  const { cases, error } = useCases();
  const [query, setQuery] = useState(''), [only, setOnly] = useState<Which>('all'), [record, setRecord] = useState<Case | null>(null);
  const all = cases ?? [], found = all.filter(c => words(c).includes(query.trim().toLowerCase()));
  const of = (which: Which) => found.filter(c => which === 'all' || running(c) === (which === 'running')), rows = of(only);
  const open = (c: Case) => {
    try { sessionStorage.setItem(chosenKey, c.id); } catch { /* private window */ }
    location.hash = '/transfers';
  };
  return (
    <div className="page desk">
      <section className="glass-panel patients in-b" aria-labelledby="patients-title">
        <AmbulancePicture className="van drive" />
        <h2 id="patients-title">{role === 'ambulance_service' ? 'Transfers' : 'Patients'}</h2>
        <p className="lead">Patients are shown by code, never by name.</p>
        <div className="tools">
          <label className="seek">
            <span className="vh">Find a transfer</span><Icon name="search" />
            <input type="search" placeholder="Code, hospital or ambulance" value={query} onChange={e => setQuery(e.target.value)} />
          </label>
          <div className="chips" role="group" aria-label="Which transfers">
            {FILTERS.map(([which, text]) => <button key={which} aria-pressed={only === which} onClick={() => setOnly(which)}>{text}{cases && ` ${of(which).length}`}</button>)}
          </div>
          {role === 'sending_hospital' && <button className="main add" onClick={() => { location.hash = '/send'; }}>Add a patient</button>}
        </div>
        {error && <p className="err" role="alert">{error}{cases && ' Showing the last update.'}</p>}
        {rows.length > 0 && <PatientTable rows={rows} role={role} onOpen={open} onRecord={setRecord} />}
        {cases && !rows.length && <p className="empty">{all.length ? 'No transfer matches.' : NOTHING[role] ?? 'No transfers yet. They appear when a hospital sends a patient.'}</p>}
        {!cases && !error && <p role="status">Loading</p>}
      </section>
      <div className="pair">
        <NeedsYou cases={all} onOpen={open} />
        <ArrivesNext cases={all} onOpen={open} />
        <AverageTimes />
      </div>
      {record && <CaseRecord c={record} onClose={() => setRecord(null)} />}
    </div>
  );
}
