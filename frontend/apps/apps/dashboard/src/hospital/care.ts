import { HttpCareApi, type CareApi } from '@raahi/shared';
const env = import.meta.env as Record<string, string | undefined>;
export const care: CareApi = new HttpCareApi(env.RAAHI_API_URL ?? 'http://localhost:8000');
export const time = (iso?: string) => { if (!iso) return '--:--'; const d = new Date(iso); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
