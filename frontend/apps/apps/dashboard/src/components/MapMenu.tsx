import { useEffect, useRef, useState } from 'react';
import { HAS_TRAFFIC, MAP_NAME, TRAFFIC_COLOR, type Layer, type MapKind } from '../model/engine';
import { useMap } from './CityMap';
import { Icon } from './icons';
import { time } from './ui';

const ABOUT: Record<MapKind, string> = { google: 'With Google’s own live traffic', mapbox: '3D houses, with Mapbox traffic', osm: 'Plain roads. Needs no map service', cesium: '3D ground and houses' };
const LAYER: Record<Layer, string> = { traffic: 'Live traffic', routes: 'Routes', incidents: 'Road reports', hospitals: 'Other hospitals', ambulances: 'Ambulances' };
const SOURCE: Record<MapKind, string> = {
  google: 'Map and traffic: Google. Hospital areas: © OpenStreetMap contributors. Google’s terms exclude emergency response: for looking only.', mapbox: 'Map and traffic: © Mapbox, © OpenStreetMap contributors.',
  osm: 'Roads of Gurugram from OpenStreetMap, drawn by RAAHI. Areas outside the city are empty.', cesium: 'Ground and houses: Cesium ion. Roads: © OpenStreetMap contributors.',
};
export const LEVEL = { low: 'Moving well', moderate: 'Some traffic', heavy: 'Heavy', severe: 'Very heavy', closed: 'Closed' } as const;
/** What the colours mean, and honestly what is known about how fresh they are. */
export function Legend() {
  const { kind, traffic, layers } = useMap();
  if (!HAS_TRAFFIC[kind]) return <p className="soft small">{MAP_NAME[kind]} has no live traffic here. Choose Google Maps or Mapbox to see it.</p>;
  if (!layers.traffic) return <p className="soft small">Live traffic is hidden.</p>;
  const old = traffic.at > 0 && Date.now() - traffic.at > 600000;
  return <div className="legendbox" data-feed={traffic.state}>{kind === 'mapbox' ? <><ul className="legend">{(Object.keys(LEVEL) as (keyof typeof LEVEL)[]).map(l => <li key={l}><i className={l} style={{ background: TRAFFIC_COLOR[l] }} />{LEVEL[l]}</li>)}</ul>
      <p className="soft small">{traffic.state === 'failed' ? 'Mapbox did not send traffic. The roads may be busy.' : traffic.state === 'loading' ? 'Asking Mapbox.' : traffic.state === 'nothing' ? 'Mapbox knows nothing about the roads in view.' : `Last seen from Mapbox at ${time(new Date(traffic.at).toISOString())}${old ? ', which is old' : ''}. An estimate, new about every 8 minutes.`} No colour: not known, never “clear”. Each side of a road has its own colour.</p></>
    : <><ul className="legend"><li><i style={{ background: '#16e0a3' }} />Fast</li><li><i style={{ background: '#ffcf43' }} />Slower</li><li><i style={{ background: '#f24e42' }} />Slow</li><li><i style={{ background: '#a92727' }} />Very slow</li></ul><p className="soft small">Google’s own colours. Google does not say when it saw the traffic, so no time is shown. No colour: not known.</p></>}</div>;
}
/** Which map, what is on it, and where it comes from. */
export function MapMenu() {
  const m = useMap(), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const out = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false); }; document.addEventListener('pointerdown', out); document.addEventListener('keydown', out); return () => { document.removeEventListener('pointerdown', out); document.removeEventListener('keydown', out); }; }, [open]);
  const full = () => void (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
  return <div className="mapmenu" ref={box}><button className="round wide" aria-expanded={open} aria-label={`Map: ${MAP_NAME[m.kind]}. Change the map or what it shows`} onClick={() => setOpen(!open)}><Icon name="layers" /><span>{MAP_NAME[m.kind]}</span></button>
    {open && <div className="menu card" role="dialog" aria-label="Map settings">
      <fieldset><legend>Map</legend><div className="maps">{(Object.keys(MAP_NAME) as MapKind[]).map(k => <button key={k} aria-pressed={m.kind === k} disabled={!!m.why[k]} onClick={() => m.choose(k)}><b>{MAP_NAME[k]}</b><small>{m.why[k] ?? ABOUT[k]}</small></button>)}</div></fieldset>
      <fieldset><legend>Show on the map</legend>{(Object.keys(LAYER) as Layer[]).map(l => { const no = l === 'traffic' && !HAS_TRAFFIC[m.kind]; return <button key={l} className="layer" role="switch" aria-checked={m.layers[l] && !no} disabled={no} onClick={() => m.setLayer(l, !m.layers[l])}><span>{LAYER[l]}</span><i /></button>; })}</fieldset>
      <Legend /><p className="soft small">{SOURCE[m.kind]}</p>
      <div className="two"><button className="plain" onClick={() => { setOpen(false); m.setFocused(true); }}>Only the map</button><button className="plain" onClick={full}>Full screen</button></div>
      <button className="link" onClick={() => { setOpen(false); location.hash = '/sources'; }}>Where the data comes from</button></div>}</div>;
}
