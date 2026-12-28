import { useState } from 'react';
import { usePoll } from '../components/ui';
import { server } from '../config';

/** In the real workspace: the way to the simulator, which is a server of its own. Nothing is simulated on this page, and it never opens by itself. */
export function SimulatorDoor() {
  const { data, error, again } = usePoll(() => server.simulator(), 5000, []), [copied, setCopied] = useState(''), url = data ? `http://${location.hostname}:${data.port}/` : '';
  const copy = async () => { try { await navigator.clipboard.writeText(data!.command); setCopied('Copied.'); } catch { setCopied('Copying was not allowed. Select the text instead.'); } };
  return <div className="page card"><div className="inner door"><h2>Simulation</h2>
    <p>Practise with made-up traffic, accidents and closed roads on the real road map of Gurugram. The simulator is a separate server: it cannot see or change transfers, ambulances, positions or reports.</p>
    <div className="two worlds"><section><span className="tag good">You are here</span><h3>Real data</h3><p>Transfers, positions and reports of this server. Nothing here is made up.</p></section><section><span className="tag sim">Separate</span><h3>Simulation</h3><p>Made-up traffic and drives. Nothing is saved.</p></section></div>
    {error && <p className="err" role="alert">{error}</p>}{!data && !error && <p role="status">Looking for the simulator</p>}
    {data?.running && <><p className="note" role="status">The simulator is running on this computer.</p><a className="main" href={url} target="_blank" rel="noreferrer">Open the simulator in a new tab</a><p className="soft small">It asks you to sign in again, with the same name and password.</p></>}
    {data && !data.running && <><p className="note" role="status">The simulator is not running.</p><h3>Start it</h3><ol className="how"><li>On the computer that runs RAAHI, open PowerShell in the main folder of the project.</li><li>Run this command and leave its window open:<code>{data.command}</code><button className="plain" onClick={() => void copy()}>Copy the command</button>{copied && <span role="status"> {copied}</span>}</li><li>Wait until it says SIMULATION ONLY. This page then shows the link.</li></ol><button className="plain" onClick={() => void again()}>Look again</button></>}
  </div></div>;
}
