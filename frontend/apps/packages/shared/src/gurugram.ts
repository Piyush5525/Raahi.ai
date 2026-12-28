import { CITY_BOUNDARY } from './boundary';
import { bearing, compass, insidePolygon, lineLength, pointAt } from './geo';
import { ARCS, findPath, joinLines, type Arc } from './roads';
import type { LngLat } from './types';

export const CITY_CENTER: LngLat = [77.058, 28.45];
export const CITY_BBOX: [number, number, number, number] = [76.982, 28.386, 77.128, 28.512];
export const inGurugram = (p: LngLat) => insidePolygon(p, CITY_BOUNDARY);

export interface Junction { id: string; name: string; detail: string; position: LngLat }
const J = (id: string, name: string, detail: string, lng: number, lat: number): Junction => ({ id, name, detail, position: [lng, lat] });
/** Real junctions at approximate positions. The roads between them are real, see roads.ts. */
export const JUNCTIONS: Junction[] = [
  J('CYB', 'Cyber Hub', 'DLF Cyber City', 77.0885, 28.495), J('SIK', 'Sikanderpur', 'MG Road', 77.093, 28.4812), J('IFF', 'IFFCO Chowk', 'NH 48 and MG Road', 77.0722, 28.4722),
  J('S29', 'Sector 29', 'Leisure Valley Road', 77.0625, 28.4685), J('GAL', 'Galleria Market', 'DLF Phase 4', 77.0825, 28.4668), J('MCC', 'Millennium City Centre', 'Metro station', 77.0727, 28.4593),
  J('SIG', 'Signature Tower', 'NH 48', 77.0583, 28.468), J('OLD', 'Old Gurugram', 'Sadar Bazar', 77.0265, 28.46), J('RAJ', 'Rajiv Chowk', 'NH 48 and Sohna Road', 77.0338, 28.4448),
  J('SUB', 'Subhash Chowk', 'Sohna Road', 77.0373, 28.4285), J('HER', 'Hero Honda Chowk', 'NH 48', 77.0103, 28.436), J('VAT', 'Vatika Chowk', 'Southern Peripheral Road', 77.0448, 28.4017),
  J('GHT', 'Ghata Chowk', 'Golf Course Road', 77.101, 28.4455), J('S56', 'Sector 56', 'Golf Course Extension', 77.099, 28.4245),
];
export const junction = (id: string) => JUNCTIONS.find(j => j.id === id)!;

export interface Edge { id: string; from: string; to: string; road: string; speedKmh: number; km: number; direction: string }
const ROADS: [string, string, string, number][] = [['CYB', 'SIK', 'Golf Course Road', 28], ['CYB', 'IFF', 'NH 48', 42], ['SIK', 'IFF', 'MG Road', 24], ['SIK', 'GAL', 'Arjun Marg', 24], ['GAL', 'MCC', 'HUDA City Road', 26], ['GAL', 'IFF', 'Sushant Lok Road', 22], ['IFF', 'SIG', 'NH 48', 42], ['IFF', 'S29', 'Leisure Valley Road', 26], ['IFF', 'MCC', 'Sector 44 Road', 30], ['S29', 'SIG', 'Sector 30 Road', 27], ['MCC', 'SIG', 'Netaji Marg', 30], ['SIG', 'RAJ', 'NH 48', 42], ['SIG', 'OLD', 'Old Delhi Road', 24], ['OLD', 'RAJ', 'Mehrauli Road', 24], ['RAJ', 'SUB', 'Sohna Road', 28], ['MCC', 'SUB', 'Netaji Subhash Marg', 34], ['RAJ', 'HER', 'NH 48', 42], ['HER', 'VAT', 'Southern Peripheral Road', 34], ['SUB', 'VAT', 'Sohna Road', 30], ['SIK', 'GHT', 'Golf Course Road', 34], ['MCC', 'GHT', 'Sector 45 Road', 28], ['GHT', 'S56', 'Golf Course Road', 32], ['S56', 'VAT', 'Golf Course Extension', 36]];
/** The carriageway of NH 48 beside two junctions, in the direction of travel. A route search would pick the service road, because the ramps are further out. */
function highway(p: LngLat, q: LngLat): Arc[] {
  const dx = q[0] - p[0], dy = q[1] - p[1], along = (a: Arc) => { const m = pointAt(a.line, a.km / 2); return ((m[0] - p[0]) * dx + (m[1] - p[1]) * dy) / (dx * dx + dy * dy); };
  const ahead = (a: Arc) => Math.abs(((bearing(a.line[0], a.line[a.line.length - 1]) - bearing(p, q) + 540) % 360) - 180) < 60;
  return ARCS.filter(a => a.road === 'Delhi-Gurugram Expressway' && ahead(a) && along(a) > 0 && along(a) < 1).sort((a, b) => along(a) - along(b));
}
/** The real road behind each named stretch. */
const PATHS = new Map<string, Arc[]>();
/** Every road appears twice, once for each direction of travel. */
export const EDGES: Edge[] = ROADS.flatMap(([a, b, road, speedKmh]) => [[a, b], [b, a]].map(([from, to]) => {
  const p = junction(from).position, q = junction(to).position, id = `${from}>${to}`, path = road === 'NH 48' ? highway(p, q) : findPath(p, q) ?? [];
  PATHS.set(id, path);
  return { id, from, to, road, speedKmh, km: lineLength(joinLines(path.map(x => x.line))), direction: compass(bearing(p, q)) };
}));
export const edge = (id: string) => EDGES.find(e => e.id === id)!;
export const edgeArcs = (id: string) => PATHS.get(id) ?? [];
const LINES = new Map(EDGES.map(e => [e.id, joinLines(edgeArcs(e.id).map(a => a.line))]));
/** The line of a stretch along the real road, in its direction of travel. */
export const edgeLine = (id: string) => LINES.get(id) ?? [];
