import { useEffect, useState } from 'react';
import { usePoll, useRun } from '../components/ui';
import { server } from '../config';

const PATIENCE_S = 150;

/** In the real workspace: starts the simulator, which is a server of its own, and opens it. Nothing is simulated on this page. */
export function SimulatorDoor() {
  const { data, error, again } = usePoll(() => server.simulator(), 3000, []), { busy, error: refused, run } = useRun();
  const [since, setSince] = useState(0), [, tick] = useState(0), waited = since ? Math.round((Date.now() - since) / 1000) : 0, late = waited > PATIENCE_S;
  const url = data ? `http://${location.hostname}:${data.port}/` : '';
  const start = () => void run(async () => { await server.startSimulator(); setSince(Date.now()); await again(); });
  useEffect(() => { if (!since) return; const t = setInterval(() => tick(n => n + 1), 1000); return () => clearInterval(t); }, [since]);
  // it was asked for here a moment ago, so it opens as soon as it is ready
  const open = () => void run(async () => { const { ticket } = await server.simulatorPass(); location.assign(`${url}#ticket=${ticket}`); });
  useEffect(() => { if (since && data?.running) open(); }, [since, data?.running, url]);
  return (
    <div className="page card">
      <div className="inner door">
        <h2>Simulation</h2>
        <p>Watch an ambulance drive between two hospitals with turn-by-turn directions, and try traffic, accidents and closed roads. Everything in it is made up and nothing is saved.</p>
        {(error || refused) && <p className="err" role="alert">{refused || error}</p>}
        {!data && !error && <p role="status">Looking for the simulator</p>}
        {data?.running && <button className="main big" disabled={busy} onClick={open}>Open the simulation</button>}
        {data && !data.running && (!since || late) && <button className="main big" disabled={busy} onClick={start}>Start the simulation</button>}
        {data && !data.running && since > 0 && !late && <div className="working" role="status"><i />Starting, {waited} s. It takes about a minute.</div>}
        {late && !data?.running && <p className="err" role="alert">It has not started. The reason is in data/simulator.txt on the server.</p>}
      </div>
    </div>
  );
}
