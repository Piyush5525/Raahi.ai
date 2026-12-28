import { ROLE_LABEL, type Role } from '@raahi/shared';
import { useContext } from 'react';
import { useMap } from '../components/CityMap';
import { Facts, SignOutContext, usePoll } from '../components/ui';
import { server } from '../config';
import { MAP_NAME, type MapKind } from '../model/engine';

/** Who is signed in, and the settings of this device. */
export function AccountPage({ role, name }: { role: string; name: string }) {
  const out = useContext(SignOutContext), { kind, why, choose } = useMap(), { data, error } = usePoll(() => (role === 'operator' ? Promise.resolve({ username: name, role: 'operator' as never, hospital: null, ambulance: null }) : server.me()), 600000, []), me = data;
  return <div className="page card"><div className="inner"><h2>My account</h2>{error && <p className="err" role="alert">{error}</p>}{!data && !error && <p role="status">Loading</p>}
    {me && <Facts rows={[['Signed in as', me.username], ['Role', ROLE_LABEL[role as Role]], ['Hospital', me.hospital?.name], ['Ambulance', me.ambulance ?? (role === 'driver' ? 'None is registered for you yet' : null)]]} />}
    <h3>Map on this device</h3><div className="pick">{(Object.keys(MAP_NAME) as MapKind[]).map(k => <button key={k} aria-pressed={k === kind} disabled={!!why[k]} title={why[k]} onClick={() => choose(k)}>{MAP_NAME[k]}</button>)}</div>
    <h3>Password</h3><p>The owner of the server makes the accounts and the passwords. They cannot be changed here.</p>
    <h3>More</h3><p><a href="#/sources">Data sources</a></p>{['driver', 'operator', 'ambulance_service'].includes(role) && <p><a href="#/journeys">Test journeys</a></p>}<button className="main" onClick={out}>Sign out</button></div></div>;
}
