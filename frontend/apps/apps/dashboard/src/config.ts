import { Backend, checkMapboxToken, HttpApi, type Geo, type MapConfig } from '@raahi/shared';
const env = import.meta.env as Record<string, string | undefined>;

export const MAPBOX_TOKEN = checkMapboxToken(env.RAAHI_MAPBOX_TOKEN);
/** The built web pages come from the server itself, in the browser and in the desktop app, so they ask the address they came from. */
export const server = new Backend(import.meta.env.DEV ? (env.RAAHI_API_URL ?? 'http://127.0.0.1:8000') : '');
export const api = new HttpApi(server);

let kept: Promise<Geo> | null = null;
/** The Gurugram roads, asked for once. */
export const roads = () => (kept ??= server.roads().catch(e => { kept = null; throw e; }));
let maps: Promise<MapConfig> | null = null;
/** Keys made for browsers. The server gives them only to people who are signed in; they are not built into the page. */
export const mapConfig = () => (maps ??= server.mapConfig().catch(e => { maps = null; throw e; }));
