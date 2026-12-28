import { Backend, checkMapboxToken, HttpApi, HttpCareApi, type CareApi, type Geo, type RaahiApi, type Role } from '@raahi/shared';
import Constants from 'expo-constants';
const x = (Constants.expoConfig?.extra ?? {}) as { mapboxToken?: string; apiUrl?: string };

export const MAPBOX_TOKEN = checkMapboxToken(x.mapboxToken);
export const API_URL = x.apiUrl ?? 'http://localhost:8000';
/** The one client of the RAAHI server. The two older ones below only pass on to it. */
export const server = new Backend(API_URL);
export const api: RaahiApi = new HttpApi(server);
export const care: CareApi = new HttpCareApi(server);
let kept: Promise<Geo> | null = null;
/** The Gurugram roads from OpenStreetMap, kept on our server and asked for once. */
export const roads = () => (kept ??= server.roads().catch(e => { kept = null; throw e; }));
/** Who is signed in. Kept in the safe storage of the phone. */
export interface Signed { token: string; name: string; role: Role }
