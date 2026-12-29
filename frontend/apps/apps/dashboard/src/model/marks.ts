import { lineLength, pointAt, type LngLat } from '@raahi/shared';
import type { CityTrip, Mark } from './engine';
import { headingOn, vanAt } from './van';

const safe = (t: string) => t.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
/** An ambulance with its time to go, for the maps of the providers. `turned`: how far the map itself is turned. */
export const carHtml = (t: CityTrip, turned = 0) => `${vanHtml(t.at ? headingOn(t.line, t.at, t.heading) - turned : 90)}${t.on && (t.big || t.small) ? `<span class="cartag">${t.big ? `<b>${safe(t.big)}</b>` : ''}${safe(t.small ?? '')}</span>` : ''}`;
/** The 3D ambulance from its right side, or the plain sign until its pictures are drawn. */
export const vanHtml = (heading: number) => { const v = vanAt(heading); return v ? `<img class="van3d" src="${v.url}" alt="" draggable="false">` : AMBULANCE; };

/** The drawn marks that every map shares. */
export const AMBULANCE = '<svg viewBox="-20 -20 40 40" aria-hidden="true"><path d="M-14-9H4V7h-18zM4-4h5l5 5v6H4z" fill="#fff"/><path d="M-5-6v9M-9.5-1.5h9" stroke="#d93636" stroke-width="2.800"/><circle cx="-7" cy="8" r="3.600" fill="#1d2147"/><circle cx="8" cy="8" r="3.600" fill="#1d2147"/></svg>';
export const GOAL = '<svg width="38" height="48" viewBox="0 0 38 48" aria-hidden="true"><path d="M19 46C-4 28 0 2 19 2s23 26 0 44z" fill="#d93636" stroke="#fff" stroke-width="3"/><path d="M19 11v16M11 19h16" stroke="#fff" stroke-width="5"/></svg>';
export const at = (i: Mark): LngLat => (lineLength(i.path) > 0 ? pointAt(i.path, lineLength(i.path) * 0.4) : i.path[0]);
