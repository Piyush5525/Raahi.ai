import { useSyncExternalStore } from 'react';

/** The language and the voice of this device. They stay when somebody signs out, because the device stays in the vehicle or on the desk. */
export type Lang = 'en' | 'hi';
interface Choice { lang: Lang; muted: boolean }

const KEY = 'raahi.language';
const read = (): Choice => {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<Choice>;
    return { lang: kept.lang === 'hi' ? 'hi' : 'en', muted: kept.muted === true };
  } catch {
    return { lang: 'en', muted: false };
  }
};
let now = read();
const listeners = new Set<() => void>();
const listen = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; };

export const choice = () => now;
export function choose(change: Partial<Choice>) {
  now = { ...now, ...change };
  try { localStorage.setItem(KEY, JSON.stringify(now)); } catch { /* private window */ }
  if (now.muted && 'speechSynthesis' in window) speechSynthesis.cancel();
  listeners.forEach(f => f());
}
export const useLanguage = () => useSyncExternalStore(listen, choice);
