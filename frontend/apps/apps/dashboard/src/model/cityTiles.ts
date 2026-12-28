import { VectorTile } from '@mapbox/vector-tile';
import { PbfReader } from 'pbf';
import { server } from '../config';
import { DAY, NIGHT } from './cityStyle';

/** The tiles of our own server for the globe view: decoded, and drawn as pictures for the ground. MapLibre reads the same tiles by itself. */
export const DEEPEST = 15;
const kept = new Map<string, Promise<VectorTile | null>>();
export function tileAt(z: number, x: number, y: number): Promise<VectorTile | null> {
  const key = `${z}/${x}/${y}`, had = kept.get(key); if (had) { kept.delete(key); kept.set(key, had); return had; }
  const got = fetch(`${server.base}/v1/map/tiles/${key}`, { headers: { Authorization: `Bearer ${server.token ?? ''}` } }).then(async r => { if (r.status === 204) return null; if (!r.ok) throw new Error(String(r.status)); return new VectorTile(new PbfReader(new Uint8Array(await r.arrayBuffer()))); });
  got.catch(() => kept.delete(key)); kept.set(key, got); if (kept.size > 90) kept.delete(kept.keys().next().value!); return got;
}
type Look = (typeof DAY);
const LAND: [string, keyof Look][] = [['homes', 'homes'], ['farm', 'farm'], ['industry', 'industry'], ['shops', 'shops'], ['site', 'site'], ['school', 'school'], ['grass', 'grass'], ['wood', 'wood'], ['park', 'park'], ['sport', 'sport'], ['hospital', 'hospital'], ['wetland', 'wetland'], ['water', 'water']];
/** Metres across, wide enough to be seen from above. */
const ROADS: [string, string, number, keyof Look, keyof Look][] = [['service', 'service', 5, 'small', 'smallEdge'], ['minor', '', 9, 'small', 'smallEdge'], ['main', 'tertiary', 15, 'second', 'secondEdge'], ['main', 'secondary', 20, 'second', 'secondEdge'], ['main', 'primary', 26, 'first', 'firstEdge'], ['main', 'trunk', 32, 'trunk', 'trunkEdge'], ['main', 'motorway', 34, 'motor', 'motorEdge']];
/** One square of the ground. Deeper than the tiles go, a part of the last one is enlarged. */
export async function ground(z: number, x: number, y: number, night: boolean, size = 512): Promise<HTMLCanvasElement> {
  const c = document.createElement('canvas'), g = c.getContext('2d')!, look = night ? NIGHT : DAY, over = Math.max(0, z - DEEPEST), part = 2 ** over, tile = await tileAt(z - over, x >> over, y >> over); c.width = c.height = size;
  g.fillStyle = look.ground; g.fillRect(0, 0, size, size); if (!tile) return c; const k = (size * part) / 4096; g.setTransform(1, 0, 0, 1, -(x % part) * size, -(y % part) * size); g.lineCap = g.lineJoin = 'round';
  const px = (size / ((40075016.7 * Math.cos(0.497)) / 2 ** z)), each = (layer: string, f: (p: Path2D, props: Record<string, unknown>) => void) => { const l = tile.layers[layer]; if (!l) return; for (let i = 0; i < l.length; i++) { const v = l.feature(i), p = new Path2D(); for (const ring of v.loadGeometry()) { ring.forEach((q, n) => (n ? p.lineTo(q.x * k, q.y * k) : p.moveTo(q.x * k, q.y * k))); if (v.type === 3) p.closePath(); } f(p, v.properties); } };
  const land = new Map<string, Path2D>(); each('land', (p, v) => { const kind = String(v.kind); (land.get(kind) ?? land.set(kind, new Path2D()).get(kind)!).addPath(p); }); for (const [kind, ink] of LAND) { const p = land.get(kind); if (p) { g.fillStyle = look[ink]; g.fill(p, 'evenodd'); } }
  g.strokeStyle = look.stream; g.lineWidth = Math.max(0.8, 5 * px); each('stream', p => g.stroke(p));
  const roads = ROADS.map(() => new Path2D()); each('service', p => roads[0].addPath(p)); each('minor', p => roads[1].addPath(p)); each('main', (p, v) => { const n = ROADS.findIndex(r => r[1] === v.kind); if (n > 1 && v.under !== 1) roads[n].addPath(p); });
  const least = (n: number) => (n > 3 ? 1.8 : n > 1 ? 1 : n ? 0.45 : 0.3); for (const top of [0, 1]) ROADS.forEach(([, , w, ink, edge], n) => { const width = Math.max(least(n), w * px * 0.9); if (!top && width < 1.4) return; g.lineWidth = top ? width : width + Math.max(1, width * 0.16); g.strokeStyle = look[top ? ink : edge]; g.stroke(roads[n]); });
  g.strokeStyle = look.rail; g.lineWidth = Math.max(0.8, 4 * px); each('rail', p => g.stroke(p)); return c;
}
/** The outlines of the buildings of one square, in degrees, with the height where OpenStreetMap knows it. A building on the edge belongs to one square only. */
export async function houses(z: number, x: number, y: number): Promise<{ ring: number[]; h: number | null }[]> {
  const l = (await tileAt(z, x, y))?.layers.building, out: { ring: number[]; h: number | null }[] = [], n = 2 ** z; if (!l) return out;
  for (let i = 0; i < l.length; i++) {
    const v = l.feature(i); for (const ring of v.loadGeometry()) {
      let area = 0, cx = 0, cy = 0; for (let j = 0; j < ring.length; j++) { const a = ring[j], b = ring[(j + 1) % ring.length]; area += a.x * b.y - b.x * a.y; cx += a.x; cy += a.y; } cx /= ring.length; cy /= ring.length;
      if (area <= 0 || ring.length < 4 || cx < 0 || cy < 0 || cx >= 4096 || cy >= 4096) continue; // a hole, or the neighbour's
      out.push({ ring: ring.slice(0, -1).flatMap(p => [((x + p.x / 4096) / n) * 360 - 180, (Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + p.y / 4096)) / n))) * 180) / Math.PI]), h: typeof v.properties.h === 'number' ? v.properties.h : null });
    }
  }
  return out;
}
