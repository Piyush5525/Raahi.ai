import { Backend, HttpApi, type CityTiles, type Geo, type MapConfig } from '@raahi/shared';
const env = import.meta.env as Record<string, string | undefined>;

/** The built web pages come from the server itself, in the browser and in the desktop app, so they ask the address they came from. */
export const server = new Backend(import.meta.env.DEV ? (env.RAAHI_API_URL ?? 'http://127.0.0.1:8000') : '');
export const api = new HttpApi(server);

let kept: Promise<Geo> | null = null;
/** The Gurugram roads, asked for once. */
export const roads = () => (kept ??= server.roads().catch(e => { kept = null; throw e; }));
let named: Promise<Geo> | null = null;
/** Names of places on our own map. Without them the map is still whole. */
export const places = () => (named ??= server.places().catch(e => { named = null; throw e; }));
let tiles: Promise<CityTiles> | null = null;
/** Whether the server has the detailed map of the city. */
export const cityTiles = () => (tiles ??= server.cityTiles().catch(e => { tiles = null; throw e; }));
let maps: Promise<MapConfig> | null = null;
/** Keys made for browsers. The server gives them only to people who are signed in, and only for a service that the owner approved. None is built into the page. */
export const mapConfig = () => (maps ??= server.mapConfig().catch(e => { maps = null; throw e; }));
/** This page came from the simulator: a server of its own, without real records. That server marks its page. */
export const SIMULATOR = document.documentElement.dataset.simulation === 'yes';
