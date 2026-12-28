import { useEffect, useRef, useState } from 'react';
import { HAS_TRAFFIC, MAP_NAME, TRAFFIC_COLOR, type Layer, type MapKind } from '../model/engine';
import { useMap } from './CityMap';
import { Icon } from './icons';
import { useShell } from './shell';
import { time } from './ui';

const ABOUT: Record<MapKind, string> = { city: 'Real roads, decorative buildings', google: 'Google live traffic', mapbox: '3D buildings, Mapbox traffic', osm: 'Our own map, 2D and 3D, free', cesium: '3D terrain and aerial pictures' }, PLAIN_3D = 'Globe view of our own data';
const LAYER: Record<Layer, string> = { traffic: 'Live traffic', routes: 'Routes', incidents: 'Road reports', hospitals: 'Other hospitals', ambulances: 'Ambulances' };
const SOURCE: Record<MapKind, string> = {
  city: 'Roads: © OpenStreetMap contributors. Buildings and trees are decoration, not real ones. The colours of a way come only from live speeds.',
  google: 'Map and traffic: Google. Hospital areas: © OpenStreetMap contributors. Google’s terms exclude emergency response: for looking only.', mapbox: 'Map and traffic: © Mapbox, © OpenStreetMap contributors.',
  osm: 'Map data: © OpenStreetMap contributors, prepared on our own server. It ends at the border of Gurugram. In 3D, almost all heights of buildings are only illustrative: OpenStreetMap knows few of them.', cesium: 'Terrain, aerial pictures and buildings: Cesium ion.  OpenStreetMap knows few buildings of Gurugram, so many are missing. Roads: © OpenStreetMap contributors.',
};
export const LEVEL = { low: 'Moving well', moderate: 'Some traffic', heavy: 'Heavy', severe: 'Very heavy', closed: 'Closed' } as const;
/** What the colours mean, and honestly what is known about how fresh they are. */
export function Legend() {
  const { kind, traffic, layers, why } = useMap();
  if (!HAS_TRAFFIC[kind]) return <div data-feed="none">{why.google && why.mapbox ? <><p className="small"><b>Live traffic unavailable</b></p><p className="soft small">Its services are switched off.</p></> : <p className="soft small">“Live traffic” opens {MAP_NAME[why.mapbox ? 'google' : 'mapbox']}, which has it. {MAP_NAME[kind]} does not.</p>}</div>;
  if (!layers.traffic) return <p className="soft small">Live traffic is hidden.</p>;
  const old = traffic.at > 0 && Date.now() - traffic.at > 600000;
  return <div className="legendbox" data-feed={traffic.state}>{kind === 'mapbox' ? <><ul className="legend">{(Object.keys(LEVEL) as (keyof typeof LEVEL)[]).map(l => <li key={l}><i className={l} style={{ background: TRAFFIC_COLOR[l] }} />{LEVEL[l]}</li>)}</ul>
      <p className="soft small">{traffic.state === 'failed' ? 'Mapbox did not send traffic. The roads may be busy.' : traffic.state === 'loading' ? 'Asking Mapbox.' : traffic.state === 'nothing' ? 'Mapbox knows nothing about the roads in view.' : `Last seen from Mapbox at ${time(new Date(traffic.at).toISOString())}${old ? ', which is old' : ''}. An estimate, new about every 8 minutes.`} No colour: not known, never “clear”. Each side of a road has its own colour.</p></>
    : <><ul className="legend"><li><i style={{ background: '#16e0a3' }} />Fast</li><li><i style={{ background: '#ffcf43' }} />Slower</li><li><i style={{ background: '#f24e42' }} />Slow</li><li><i style={{ background: '#a92727' }} />Very slow</li></ul><p className="soft small">Colours by Google. Google does not publish when it observed the traffic. No colour: not known.</p></>}</div>;
}
/** What the lines and signs of our own map mean. Only what is on the map now is explained. On a phone it is folded. */
export function MapKey({ has, sim }: { /** In the simulation: with the colours of its traffic. */ sim?: boolean; has: { other: boolean; doubt: boolean; blocked: boolean; closed: boolean; partial: boolean; report: boolean } }) {
  const { kind } = useMap(), [open, setOpen] = useState(() => innerWidth >= 1180 && sim === undefined);
  if (kind !== 'osm' && kind !== 'cesium' && sim === undefined) return null;
  const all: [string, string, string, boolean][] = [['way', '', 'Selected route', true], ['other', '', 'Other route', has.other], ['doubt', '', 'Uncertain route', has.doubt], ['blocked', '', 'Blocked route', has.blocked], ['shut', '', 'Closed road', has.closed], ['slow', '', 'Partly blocked', has.partial], ['sign', '?', 'Unverified report', has.report], ['sign h', 'H', 'Hospital', true], ...(sim ? [['jam low', '', 'Free flow', true], ['jam moderate', '', 'Moderate', true], ['jam heavy', '', 'Heavy', true], ['jam severe', '', 'Severe', true]] as [string, string, string, boolean][] : [])], none = sim !== undefined;
  return <div className={`mapkey${open ? '' : ' shut'}`}><button aria-expanded={open} onClick={() => setOpen(!open)}>Legend</button>{open && <ul>{all.filter(x => x[3]).map(([c, s, t]) => <li key={t}><i className={c} aria-hidden="true">{s}</i>{t}</li>)}{none && <li>{sim ? 'No colour: not known' : 'Traffic feed lost: not known'}</li>}</ul>}</div>;
}
/** On a phone the bar at the top has no room for these. */
function ViewOnPhone() {
  const { view, setView, setFollow } = useShell();
  return <fieldset className="onphone"><legend>View</legend><div className="two">{([['3d', '3D'], ['top', 'Top view']] as const).map(([v, name]) => <button key={v} className={view === v ? 'main' : 'plain'} aria-pressed={view === v} onClick={() => { setFollow(false); setView(v); }}>{name}</button>)}</div></fieldset>;
}
/** Which map, what is on it, and where it comes from. */
export function MapMenu() {
  const m = useMap(), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const out = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false); }; document.addEventListener('pointerdown', out); document.addEventListener('keydown', out); return () => { document.removeEventListener('pointerdown', out); document.removeEventListener('keydown', out); }; }, [open]);
  // our own maps have no live traffic: switching it on opens the map that has it
  const other = (['mapbox', 'google'] as const).find(k => m.kinds.includes(k) && !m.why[k]);
  const full = () => void (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
  return <div className="mapmenu" ref={box}><button className="glass-panel bar square" aria-expanded={open} aria-label={`Map: ${MAP_NAME[m.kind]}. Change the map or what it shows`} onClick={() => setOpen(!open)}><Icon name="layers" /></button>
    {open && <div className="menu card" role="dialog" aria-label="Map settings">
      <fieldset><legend>Map</legend><div className="maps">{m.kinds.map(k => <button key={k} aria-pressed={m.kind === k} disabled={!!m.why[k]} onClick={() => m.choose(k)}><b>{MAP_NAME[k]}</b><small>{m.why[k] ?? (k === 'cesium' && m.config?.off.cesium ? PLAIN_3D : ABOUT[k])}</small></button>)}</div></fieldset>
      <ViewOnPhone />
      <fieldset><legend>Show on the map</legend>{(Object.keys(LAYER) as Layer[]).map(l => { const no = l === 'traffic' && !HAS_TRAFFIC[m.kind]; return <button key={l} className="layer" role="switch" aria-checked={m.layers[l] && !no} disabled={no && !other} onClick={() => { if (no && other) { m.setLayer(l, true); m.choose(other); } else m.setLayer(l, !m.layers[l]); }}><span>{LAYER[l]}</span><i /></button>; })}</fieldset>
      <Legend /><p className="soft small">{m.kind === 'cesium' && m.config?.off.cesium ? 'Roads and buildings: © OpenStreetMap contributors. The ground is flat, and almost all heights of buildings are only illustrative. Cesium ion is switched off.' : SOURCE[m.kind]}</p>
      <div className="two"><button className="plain" onClick={() => { setOpen(false); m.setFocused(true); }}>Only the map</button><button className="plain" onClick={full}>Full screen</button></div>
      <button className="link" onClick={() => { setOpen(false); location.hash = '/sources'; }}>Data sources</button></div>}</div>;
}
