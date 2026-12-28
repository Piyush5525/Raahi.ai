import { Backend, checkMapboxToken, HttpApi, type Geo } from '@raahi/shared';
const env = import.meta.env as Record<string, string | undefined>;

export const MAPBOX_TOKEN = checkMapboxToken(env.RAAHI_MAPBOX_TOKEN);
/** True inside the Windows and Mac app. */
export const IS_DESKTOP = navigator.userAgent.includes('Electron');
/** The built web pages come from the server itself, so they ask the address they came from. */
export const server = new Backend(import.meta.env.DEV || IS_DESKTOP ? (env.RAAHI_API_URL ?? 'http://127.0.0.1:8000') : '');
export const api = new HttpApi(server);

let kept: Promise<Geo> | null = null;
/** The Gurugram roads, asked for once. */
export const roads = () => (kept ??= server.roads().catch(e => { kept = null; throw e; }));
