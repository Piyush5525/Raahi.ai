import { CITY_BBOX, inGurugram, JUNCTIONS } from './gurugram';
import type { LngLat, Place } from './types';

const known: Place[] = JUNCTIONS.map(j => ({ id: j.id, name: j.name, detail: j.detail, position: j.position, inCoverage: true }));
export const SUGGESTED_PLACES = ['RAJ', 'SUB', 'MCC'].map(id => known.find(p => p.id === id)!);

/** Known junctions first, then Mapbox results. Places outside the city are returned but marked, so the app can explain why. */
export async function searchPlaces(query: string, mapboxToken: string, signal?: AbortSignal): Promise<Place[]> {
  const q = query.trim().toLowerCase();
  if (!q) return SUGGESTED_PLACES;
  const local = known.filter(p => `${p.name} ${p.detail}`.toLowerCase().includes(q));
  if (!mapboxToken || q.length < 3) return local;
  try {
    const [w, s, e, n] = CITY_BBOX;
    const params = new URLSearchParams({ q: query, limit: '6', country: 'in', language: 'en', proximity: `${(w + e) / 2},${(s + n) / 2}`, access_token: mapboxToken });
    const res = await fetch(`https://api.mapbox.com/search/geocode/v6/forward?${params}`, { signal });
    if (!res.ok) return local;
    const data = await res.json() as { features?: { id: string; geometry: { coordinates: LngLat }; properties: { name: string; place_formatted?: string } }[] };
    const names = new Set(local.map(p => p.name.toLowerCase()));
    const found = (data.features ?? []).map(f => ({ id: f.id, name: f.properties.name, detail: f.properties.place_formatted ?? '', position: f.geometry.coordinates, inCoverage: inGurugram(f.geometry.coordinates) }));
    return [...local, ...found.filter(p => !names.has(p.name.toLowerCase())).sort((a, b) => Number(b.inCoverage) - Number(a.inCoverage))].slice(0, 8);
  } catch { return local; }
}
