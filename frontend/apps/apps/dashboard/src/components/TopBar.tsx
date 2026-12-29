import { clock } from '@raahi/shared';
import { MapMenu } from './MapMenu';
import { Icon } from './icons';
import { useShell } from './shell';
import { MuteButton } from '../language/LanguagePicker';

interface Props {
  title: string; online: boolean;
  view: '3d' | 'top'; onView(v: '3d' | 'top'): void; onNight(): void;
  /** The live map has a search field and can follow an ambulance. */
  live: boolean;
  /** A page without a map has no buttons for one. */
  sheet: boolean;
  /** What the search field of the page finds. */
  find?: string;
  /** Only a hospital that sends patients has this button. */
  onSend?: () => void;
}

export function TopBar({ title, online, view, onView, onNight, live, sheet, find, onSend }: Props) {
  const { night, follow, setFollow, canFollow, query, setQuery, action } = useShell(), riding = live && follow;
  const show = (v: '3d' | 'top') => { setFollow(false); onView(v); };
  return (
    <header className="topbar head">
      <div className="brand glass-panel bar">
        <img src="./logo.svg" alt="RAAHI" />
        <h1 className={title.length > 14 ? 'longname' : undefined}>{title}</h1>
        <span className="when"><i className={online ? 'live' : 'live bad'} /><b>{clock()}</b></span>
      </div>
      {riding && <button className="glass-panel bar back" onClick={() => setFollow(false)}><Icon name="back" /><span>Whole city</span></button>}
      {find && !riding && (
        <label className="search glass-panel bar">
          <Icon name="search" />
          <input type="search" aria-label={find} placeholder={find} value={query} onChange={e => setQuery(e.target.value)} />
        </label>
      )}
      {!sheet && <div className="views glass-panel bar" role="group" aria-label="Map view">
        <button aria-pressed={!riding && view === '3d'} onClick={() => show('3d')}>3D</button>
        <button aria-pressed={!riding && view === 'top'} onClick={() => show('top')}>Top view</button>
        {live && <button aria-pressed={riding} disabled={!canFollow} title={canFollow ? undefined : 'No ambulance with a known place is chosen'} onClick={() => setFollow(true)}>Follow</button>}
      </div>}
      <span className="space" />
      {!sheet && <MapMenu />}
      <MuteButton />
      <button className="glass-panel bar square" aria-label={night ? 'Use day display' : 'Use night display'} onClick={onNight}><Icon name={night ? 'sun' : 'moon'} /></button>
      <span className="glass-panel bar time"><i className={online ? 'live' : 'live bad'} /><b>{clock()}</b> {new Date().toLocaleDateString('en-IN', { weekday: 'short' })}</span>
      {action && <button className="main send next" onClick={action.run}>{action.text}</button>}
      {onSend && <button className="main send" onClick={onSend}><Icon name="plus" />Send a patient</button>}
    </header>
  );
}
