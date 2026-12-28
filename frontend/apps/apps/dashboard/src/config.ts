import { checkMapboxToken, HttpApi, type RaahiApi } from '@raahi/shared';
const env = import.meta.env as Record<string, string | undefined>;

export const MAPBOX_TOKEN = checkMapboxToken(env.RAAHI_MAPBOX_TOKEN);
export const GOOGLE_CLIENT_ID = env.RAAHI_GOOGLE_WEB_CLIENT_ID ?? '';
/** True inside the Windows and Mac app. */
export const IS_DESKTOP = navigator.userAgent.includes('Electron');
export const api: RaahiApi = new HttpApi(env.RAAHI_API_URL ?? 'http://localhost:8000');
