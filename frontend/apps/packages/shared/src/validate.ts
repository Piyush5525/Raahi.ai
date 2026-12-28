export const cleanPhone = (v: string) => v.replace(/\D/g, '').replace(/^91(?=\d{10}$)/, '');
export const phoneError = (v: string) => (/^[6-9]\d{9}$/.test(cleanPhone(v)) ? '' : 'Enter a 10-digit mobile number.');
export const newPasswordError = (v: string) => (v.length >= 8 ? '' : 'Use at least 8 characters.');
export const codeError = (v: string) => (/^\d{6}$/.test(v) ? '' : 'Enter all 6 digits of the code.');

/** Everything in an app can be read by its users, so only a public Mapbox token is allowed. */
export function checkMapboxToken(token = ''): string {
  if (token.startsWith('sk.')) throw new Error('RAAHI_MAPBOX_TOKEN is a secret (sk.) token. Use a public token that starts with pk.');
  return token.startsWith('pk.') ? token : '';
}
export function timeAgo(iso: string, now = Date.now()): string {
  const m = Math.max(0, Math.round((now - Date.parse(iso)) / 60000));
  return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : `${Math.floor(m / 60)} h ${m % 60} min ago`;
}
export const clock = (t: string | number = Date.now()) => { const d = new Date(t); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
export const formatDistance = (km: number) => (km < 1 ? `${Math.max(50, Math.round(km * 20) * 50)} m` : `${km.toFixed(1)} km`);
