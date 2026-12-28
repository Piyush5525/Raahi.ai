import type { FilterSpecification, LayerSpecification, StyleSpecification } from 'maplibre-gl';

/** The look of our own map, by day and by night. Every shape comes from OpenStreetMap, through tiles that our own server made. */
interface Ink { ground: string; homes: string; shops: string; industry: string; school: string; hospital: string; park: string; grass: string; wood: string; farm: string; sport: string; site: string; water: string; wetland: string; stream: string; house: string; houseEdge: string; house3d: string; rail: string; text: string; faint: string; halo: string; big: string; edge: string; small: string; smallEdge: string; second: string; secondEdge: string; first: string; firstEdge: string; trunk: string; trunkEdge: string; motor: string; motorEdge: string; water2: string; green: string }
export const DAY: Ink = {
  ground: '#f1f2f9', homes: '#eceef8', shops: '#f3ebf6', industry: '#e8e9ef', school: '#f6efd8', hospital: '#fbdde1', park: '#cfe9cf', grass: '#deeed5', wood: '#bfdfc0', farm: '#eef3df', sport: '#c6e6d6', site: '#f0eadf', water: '#a9cff0', wetland: '#cfe4ea', stream: '#9cc5ea', house: '#dcdfee', houseEdge: '#c4c9e2', house3d: '#d5d9ee', rail: '#9aa0bd',
  text: '#2c3160', faint: '#575d88', halo: '#ffffff', big: '#4a5080', edge: '#c3c9e3', small: '#ffffff', smallEdge: '#cfd4ea', second: '#ffffff', secondEdge: '#a3abd4', first: '#ffe9b4', firstEdge: '#d3a64c', trunk: '#fcd07c', trunkEdge: '#c08524', motor: '#f8bd52', motorEdge: '#b17415', water2: '#2a5f94', green: '#2d6b41',
};
export const NIGHT: Ink = {
  ground: '#131638', homes: '#171a40', shops: '#1f1b45', industry: '#1b1d3c', school: '#25233f', hospital: '#3b1f3d', park: '#16342f', grass: '#18302f', wood: '#143a2f', farm: '#1a2a35', sport: '#173a38', site: '#232039', water: '#173a68', wetland: '#1a3550', stream: '#1f4a80', house: '#262a59', houseEdge: '#343a72', house3d: '#333a78', rail: '#5a609a',
  text: '#e3e6ff', faint: '#b4b9e6', halo: '#10132f', big: '#a4aae0', edge: '#0c0e27', small: '#353b74', smallEdge: '#0c0e27', second: '#525a9c', secondEdge: '#0c0e27', first: '#83734d', firstEdge: '#0c0e27', trunk: '#a98748', trunkEdge: '#0c0e27', motor: '#c29543', motorEdge: '#0c0e27', water2: '#8fc1f2', green: '#8fd3a4',
};
export const FONT = ['Figtree Variable', 'Segoe UI', 'sans-serif'];
type F = FilterSpecification;
const all = (...f: unknown[]) => ['all', ...f] as unknown as F, is = (k: string, ...v: string[]) => (v.length === 1 ? ['==', ['get', k], v[0]] : ['match', ['get', k], v, true, false]);
/** Width in pixels at zoom 10, 13, 15 and 18. */
const wide = (a: number, b: number, c: number, d: number, more = 0) => ['interpolate', ['exponential', 1.4], ['zoom'], 10, a + more * 0.5, 13, b + more, 15, c + more, 18, d + more * 1.4];
const SMALL = [0.2, 1.1, 5, 20], KIND: [string, string[], number[], 'second' | 'first' | 'trunk' | 'motor'][] = [['tertiary', ['tertiary'], [0.7, 2.6, 8, 28], 'second'], ['secondary', ['secondary'], [1, 3.6, 10, 34], 'second'], ['primary', ['primary'], [1.4, 4.6, 12, 38], 'first'], ['trunk', ['trunk'], [1.8, 5.6, 14, 44], 'trunk'], ['motorway', ['motorway'], [2, 6.2, 15, 46], 'motor']];
const HEIGHT_UNKNOWN = 7;

export function layers(c: Ink, solid: boolean): LayerSpecification[] {
  const out: unknown[] = [], road = (id: string, layer: string, filter: F, w: number[], colour: string, edge: string, up: number) => {
    const line = (part: string, more: object) => out.push({ id: `${id}${part}`, type: 'line', source: 'city', 'source-layer': layer, filter, layout: { 'line-cap': up ? 'butt' : 'round', 'line-join': 'round' }, ...more });
    line('-edge', { paint: { 'line-color': up ? c.big : edge, 'line-width': wide(w[0], w[1], w[2], w[3], up ? 2.6 : 1.8) } }); line('', { paint: { 'line-color': colour, 'line-width': wide(w[0], w[1], w[2], w[3]) } });
  };
  const fill = (id: string, colour: string, kinds: string[], minzoom = 0) => out.push({ id, type: 'fill', source: 'city', 'source-layer': 'land', minzoom, filter: is('kind', ...kinds), paint: { 'fill-color': colour, 'fill-antialias': true } });
  out.push({ id: 'ground', type: 'background', paint: { 'background-color': c.ground } });
  fill('homes', c.homes, ['homes']); fill('farm', c.farm, ['farm']); fill('industry', c.industry, ['industry']); fill('shops', c.shops, ['shops']); fill('site', c.site, ['site'], 12); fill('school', c.school, ['school'], 12); fill('grass', c.grass, ['grass']); fill('wood', c.wood, ['wood']); fill('park', c.park, ['park']); fill('sport', c.sport, ['sport'], 12); fill('hospital', c.hospital, ['hospital'], 11); fill('wetland', c.wetland, ['wetland']); fill('water', c.water, ['water']);
  out.push({ id: 'stream', type: 'line', source: 'city', 'source-layer': 'stream', paint: { 'line-color': c.stream, 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.8, 16, 3.5] } });
  // roads below the ground, then on it, then bridges and flyovers: as OpenStreetMap marks them
  const ground = (...f: unknown[]) => all(['==', ['get', 'up'], 0], ['==', ['get', 'under'], 0], ...f);
  out.push({ id: 'under', type: 'line', source: 'city', 'source-layer': 'main', minzoom: 12, filter: ['==', ['get', 'under'], 1], paint: { 'line-color': c.secondEdge === c.edge ? c.big : c.secondEdge, 'line-width': wide(0.8, 2.6, 8, 28), 'line-dasharray': [1.6, 1.1], 'line-opacity': 0.65 } });
  out.push({ id: 'service', type: 'line', source: 'city', 'source-layer': 'service', minzoom: 14, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': c.smallEdge, 'line-width': ['interpolate', ['exponential', 1.4], ['zoom'], 14, 1, 15, ['match', ['get', 'side'], 1, 3, 2.2], 18, ['match', ['get', 'side'], 1, 13, 9]] } }, { id: 'service-top', type: 'line', source: 'city', 'source-layer': 'service', minzoom: 15, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': c.small, 'line-width': ['interpolate', ['exponential', 1.4], ['zoom'], 15, ['match', ['get', 'side'], 1, 1.8, 1.2], 18, ['match', ['get', 'side'], 1, 11, 7.5]] } });
  road('minor', 'minor', ground(), SMALL, c.small, c.smallEdge, 0);
  const paint = (up: number) => { for (const link of [1, 0]) for (const [id, kinds, w, ink] of KIND) road(`${id}${link ? '-link' : ''}${up ? '-up' : ''}`, 'main', all(is('kind', ...kinds), ['==', ['get', 'link'], link], ['==', ['get', 'up'], up], ['==', ['get', 'under'], 0]), link ? w.map(x => x * 0.55) : w, c[ink], c[`${ink}Edge`], up); };
  paint(0);
  out.push({ id: 'house', type: 'fill', source: 'city', 'source-layer': 'building', minzoom: 14, layout: { visibility: solid ? 'none' : 'visible' }, paint: { 'fill-color': c.house, 'fill-outline-color': c.houseEdge, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 14, 0.35, 15.2, 1] } });
  paint(1); road('minor-up', 'minor', all(['==', ['get', 'up'], 1]), SMALL, c.small, c.smallEdge, 1);
  out.push({ id: 'rail', type: 'line', source: 'city', 'source-layer': 'rail', minzoom: 11, paint: { 'line-color': c.rail, 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 1, 16, 3] } }, { id: 'rail-ties', type: 'line', source: 'city', 'source-layer': 'rail', minzoom: 13, paint: { 'line-color': c.rail, 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 3, 16, 8], 'line-dasharray': [0.25, 2.4] } });
  out.push({ id: 'house3d', type: 'fill-extrusion', source: 'city', 'source-layer': 'building', minzoom: 14, layout: { visibility: solid ? 'visible' : 'none' }, paint: { 'fill-extrusion-color': c.house3d, 'fill-extrusion-height': ['coalesce', ['get', 'h'], HEIGHT_UNKNOWN], 'fill-extrusion-opacity': 0.92, 'fill-extrusion-vertical-gradient': true } });
  return out as LayerSpecification[];
}
/** Names, from the least to the most important: the last ones get their place first. */
export function names(c: Ink, night: boolean): LayerSpecification[] {
  const out: unknown[] = [], halo = { 'text-halo-color': c.halo, 'text-halo-width': 1.6 };
  const along = (id: string, layer: string, filter: F | undefined, minzoom: number, size: number[], colour: string) => out.push({ id, type: 'symbol', source: 'city', 'source-layer': layer, minzoom, ...(filter ? { filter } : {}), layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': ['interpolate', ['linear'], ['zoom'], minzoom, size[0], 17, size[1]], 'text-letter-spacing': 0.02, 'symbol-spacing': 380, 'text-max-angle': 32, 'text-padding': 6 }, paint: { 'text-color': colour, ...halo } });
  const real = ['all', ['has', 'name'], ['!', ['match', ['downcase', ['get', 'name']], ['flyover', 'underpass', 'service road', 'exit', 'entry', 'u-turn', 'road', 'uturn'], true, false]]];
  const point = (id: string, filter: F, minzoom: number, maxzoom: number, size: number[], colour: string, more: object = {}) => out.push({ id, type: 'symbol', source: 'city', 'source-layer': 'place', minzoom, maxzoom, filter, layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': ['interpolate', ['linear'], ['zoom'], minzoom, size[0], 16, size[1]], 'text-max-width': 8, 'text-padding': 5, ...more }, paint: { 'text-color': colour, ...halo } });
  out.push({ id: 'house-name', type: 'symbol', source: 'city', 'source-layer': 'building', minzoom: 16, filter: ['has', 'name'], layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-max-width': 8, 'text-padding': 8 }, paint: { 'text-color': c.faint, ...halo } });
  out.push({ id: 'land-name', type: 'symbol', source: 'city', 'source-layer': 'land', minzoom: 14.4, filter: all(['has', 'name'], is('kind', 'park', 'water', 'wood', 'sport', 'school')), layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-max-width': 7, 'text-padding': 12 }, paint: { 'text-color': ['match', ['get', 'kind'], 'water', c.water2, 'school', c.faint, c.green], ...halo } });
  along('minor-name', 'minor', all(...real.slice(1)), 14.6, [11, 14], c.faint);
  along('main-name', 'main', all(is('kind', 'tertiary', 'secondary'), ...real.slice(1)), 12.8, [11, 15], c.faint);
  point('area', is('kind', 'area') as unknown as F, 13.2, 17, [11.5, 14], c.big);
  point('village', is('kind', 'village') as unknown as F, 11.4, 17, [11.5, 15], c.text);
  along('big-name', 'main', all(is('kind', 'primary', 'trunk', 'motorway'), ...real.slice(1)), 11.4, [11.5, 16], c.text);
  point('sector', is('kind', 'sector') as unknown as F, 11.8, 17, [10.5, 17], c.big, { 'text-letter-spacing': 0.04 });
  point('station', is('kind', 'station') as unknown as F, 12.6, 22, [11, 13.5], c.text, { 'icon-image': `metro${night ? '-n' : ''}`, 'text-anchor': 'top', 'text-offset': [0, 0.75], 'text-optional': true });
  out.push({ id: 'number', type: 'symbol', source: 'city', 'source-layer': 'main', minzoom: 10, filter: all(['has', 'ref'], ['==', ['get', 'link'], 0], ['match', ['slice', ['get', 'ref'], 0, 2], ['NH', 'SH'], true, false]), layout: { 'symbol-placement': 'line', 'symbol-spacing': 520, 'icon-image': 'shield', 'icon-text-fit': 'both', 'icon-text-fit-padding': [2, 6, 2, 6], 'text-field': ['get', 'ref'], 'text-font': FONT, 'text-size': 11, 'text-rotation-alignment': 'viewport', 'icon-rotation-alignment': 'viewport', 'text-padding': 30 }, paint: { 'text-color': '#ffffff' } });
  point('city', is('kind', 'city') as unknown as F, 9, 12.2, [15, 19], c.text);
  return out as LayerSpecification[];
}
export const base = (night: boolean, solid: boolean, tiles: string): StyleSpecification => ({ version: 8, sources: { city: { type: 'vector', tiles: [tiles], minzoom: 9, maxzoom: 15, bounds: [76.6, 28.1, 77.3, 28.6] } }, light: { anchor: 'map', position: [1.3, 215, 35], intensity: night ? 0.25 : 0.38, color: '#ffffff' }, layers: [...layers(night ? NIGHT : DAY, solid), ...names(night ? NIGHT : DAY, night)] });
