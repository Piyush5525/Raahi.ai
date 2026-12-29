import { ROLE_LABEL, type Role } from '@raahi/shared';
import { useContext } from 'react';
import { useMap } from '../components/CityMap';
import { Facts, SignOutContext, usePoll } from '../components/ui';
import { server } from '../config';
import { useWordsFor } from '../language/driver';
import { LanguagePicker } from '../language/LanguagePicker';
import { MAP_NAME, type MapKind } from '../model/engine';

/** Who is signed in, and the settings of this device. */
export function AccountPage({ role, name }: { role: string; name: string }) {
  const out = useContext(SignOutContext), { kind, why, choose } = useMap(), { t } = useWordsFor(role), driver = role === 'driver';
  const { data: me, error } = usePoll(() => (role === 'operator' ? Promise.resolve({ username: name, role: 'operator' as never, hospital: null, ambulance: null }) : server.me()), 600000, []);
  return (
    <div className="page card">
      <div className="inner">
        <h2>{t.account}</h2>
        {error && <p className="err" role="alert">{error}</p>}
        {!me && !error && <p role="status">{t.loading}</p>}
        {me && <Facts rows={[[t.signedIn, me.username], [t.role, driver ? t.driver : ROLE_LABEL[role as Role]], ['Hospital', me.hospital?.name], [t.ambulance, me.ambulance ?? (driver ? t.noneYet : null)]]} />}
        <h3>{driver ? t.languageVoice : 'Spoken alerts'}</h3>
        {!driver && <p className="soft small">Messages can be shown and spoken in Hindi. The screens stay in English.</p>}
        <LanguagePicker />
        <h3>{t.mapHere}</h3>
        <div className="pick">{(Object.keys(MAP_NAME) as MapKind[]).map(k => <button key={k} aria-pressed={k === kind} disabled={!!why[k]} title={why[k]} onClick={() => choose(k)}>{MAP_NAME[k]}</button>)}</div>
        <p className="soft small">{t.password}</p>
        <h3>{t.tools}</h3>
        <p><a href="#/sources">{t.tabs.sources[0]}</a></p>
        {['driver', 'operator', 'ambulance_service'].includes(role) && <p><a href="#/journeys">{t.tabs.journeys[0]}</a></p>}
        <button className="main" onClick={out}>{t.signOut}</button>
      </div>
    </div>
  );
}
