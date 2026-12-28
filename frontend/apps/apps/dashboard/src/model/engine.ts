import type { Incident, LngLat, RoadStatus } from '@raahi/shared';
export type Move = 'in' | 'out' | 'turn' | 'home';
/** Mapbox and the built-in model both follow this, so the dashboard does not care which one is showing. */
/** An ambulance trip on the map. */
export interface CityTrip { id: string; line: LngLat[]; at: LngLat | null; to: LngLat; label: string; on: boolean; urgent: boolean }
export interface CityEngine { setTrips?(trips: CityTrip[], onPick: (id: string) => void): void; setData(incidents: Incident[], selected: string): void; setNight(night: boolean): void; setView(v: '3d' | 'top'): void; focus(p: LngLat): void; move(m: Move): void; destroy(): void }
export const STATUS_COLOR: Record<RoadStatus, string> = { open: '#1c9a69', partial: '#ee9b1d', closed: '#d93636', uncertain: '#3d7cc4' };
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
