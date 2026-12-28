/**
 * Makes src/roads.data.ts, the Gurugram road network, from OpenStreetMap. Run it again only to refresh the roads:
 *   node packages/shared/scripts/build-roads.mjs            downloads the roads
 *   node packages/shared/scripts/build-roads.mjs saved.json uses a saved Overpass answer
 * Map data (c) OpenStreetMap contributors, ODbL. Keep that credit wherever the roads are shown.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { CITY_BOUNDARY } from '../src/boundary.ts';
import { distanceKm, insidePolygon, locateOnLine } from '../src/geo.ts';

const QUERY = '[out:json][timeout:90];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified)(_link)?$"](28.375,76.965,28.525,77.145);out body geom;';
/* ASSUMPTION: usual city speeds in km/h, chosen by judgement. They are not measured. */
const KMH = { motorway: 42, trunk: 42, primary: 34, secondary: 28, tertiary: 24, unclassified: 18, motorway_link: 28, trunk_link: 28, primary_link: 24, secondary_link: 22, tertiary_link: 20 };

async function load() {
  if (process.argv[2]) return JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const res = await fetch('https://overpass-api.de/api/interpreter', { method: 'POST', body: new URLSearchParams({ data: QUERY }), headers: { 'User-Agent': 'road-extract/1.0' } });
  if (!res.ok) throw new Error(`Overpass answered ${res.status}. Try again in a few minutes.`);
  return res.json();
}
/** Drops points that move the line by less than 3 metres. */
function thin(line) {
  if (line.length < 3) return line;
  let far = 0, at = 0;
  for (let i = 1; i < line.length - 1; i++) { const d = locateOnLine([line[0], line.at(-1)], line[i]).offKm; if (d > far) { far = d; at = i; } }
  /* A loop that ends where it starts has no chord, so it is always split. */
  return far < 0.003 ? [line[0], line.at(-1)] : [...thin(line.slice(0, at + 1)).slice(0, -1), ...thin(line.slice(at))];
}

const blocked = v => ['no', 'private', 'military'].includes(v);
const ways = (await load()).elements.filter(w => w.type === 'way' && !blocked(w.tags.access) && !blocked(w.tags.motor_vehicle));
const uses = new Map();
for (const w of ways) w.nodes.forEach((n, i) => uses.set(n, (uses.get(n) ?? 0) + (i === 0 || i === w.nodes.length - 1 ? 2 : 1)));

/* Cut every road where it meets another one. */
let links = [];
for (const w of ways) {
  const t = w.tags, points = w.geometry.map(g => [g.lon, g.lat]);
  const way = t.oneway === '-1' ? -1 : t.oneway === 'yes' || t.junction === 'roundabout' || (t.highway === 'motorway' && t.oneway !== 'no') ? 1 : 0;
  for (let i = 1, start = 0; i < points.length; i++) {
    if (uses.get(w.nodes[i]) < 2) continue;
    let line = points.slice(start, i + 1), a = w.nodes[start], b = w.nodes[i]; start = i;
    if (way < 0) { line = line.reverse(); [a, b] = [b, a]; }
    if (a !== b && line.every(p => insidePolygon(p, CITY_BOUNDARY))) links.push({ a, b, line: thin(line), name: t['name:en'] ?? t.name ?? t.ref ?? '', kmh: KMH[t.highway], oneWay: way !== 0 });
  }
}
/* Keep only places that can be reached from everywhere and left again. */
const walk = (seed, next) => { const seen = new Set([seed]), todo = [seed]; while (todo.length) for (const n of next.get(todo.pop()) ?? []) if (!seen.has(n)) { seen.add(n); todo.push(n); } return seen; };
const out = new Map(), into = new Map(), add = (m, k, v) => m.set(k, [...(m.get(k) ?? []), v]);
for (const l of links) { add(out, l.a, l.b); add(into, l.b, l.a); if (!l.oneWay) { add(out, l.b, l.a); add(into, l.a, l.b); } }
let keep = new Set(); const tried = new Set();
for (const n of out.keys()) { if (tried.has(n)) continue; const f = walk(n, out), g = walk(n, into), both = new Set([...f].filter(x => g.has(x))); both.forEach(x => tried.add(x)); if (both.size > keep.size) keep = both; }
links = links.filter(l => keep.has(l.a) && keep.has(l.b));

const id = new Map([...keep].map((n, i) => [n, i])), names = [...new Set(links.map(l => l.name))], E = 1e5;
const rows = links.map(l => { let px = 0, py = 0; return [id.get(l.a), id.get(l.b), names.indexOf(l.name), l.kmh, l.oneWay ? 1 : 0, ...l.line.flatMap(p => { const x = Math.round(p[0] * E), y = Math.round(p[1] * E), d = [x - px, y - py]; px = x; py = y; return d; })]; });
const km = links.reduce((s, l) => s + l.line.slice(1).reduce((k, p, i) => k + distanceKm(l.line[i], p), 0), 0);
writeFileSync(new URL('../src/roads.data.ts', import.meta.url), `/* Made by scripts/build-roads.mjs. Do not edit. Map data (c) OpenStreetMap contributors, ODbL. */
export const ROAD_NAMES: string[] = ${JSON.stringify(names)};
/** from, to, name, km/h, one way, then points in 1/100000 degree, each as the step from the point before. */
export const ROAD_ROWS: number[][] = JSON.parse('${JSON.stringify(rows)}');
`);
console.log(`${keep.size} junctions, ${links.length} roads, ${Math.round(km)} km, ${names.length} names`);
