import { checkMapboxToken, HttpApi, HttpCareApi, type CareApi, type RaahiApi } from '@raahi/shared';
import Constants from 'expo-constants';
const x = (Constants.expoConfig?.extra ?? {}) as { mapboxToken?: string; apiUrl?: string; googleWebClientId?: string; googleIosClientId?: string };

export const MAPBOX_TOKEN = checkMapboxToken(x.mapboxToken);
export const GOOGLE_WEB_CLIENT_ID = x.googleWebClientId ?? '';
export const GOOGLE_IOS_CLIENT_ID = x.googleIosClientId ?? '';
export const api: RaahiApi = new HttpApi(x.apiUrl ?? 'http://localhost:8000');
export const care: CareApi = new HttpCareApi(x.apiUrl ?? 'http://localhost:8000');
export const setToken = (t: string | null) => { api.setToken(t); care.setToken(t); };
