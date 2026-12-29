import { useEffect, useRef, useState } from 'react';
import { useWordsFor } from '../language/driver';
import { Icon, type IconName } from './icons';

export interface Tab { id: string; name: string; short: string; icon: IconName }
/** So many tabs fit beside "More" on a phone. */
const ON_PHONE = 4;

export function TabBar({ tabs, current, onOpen, onSignOut, user, role }: { role: string; tabs: Tab[]; current: string; onOpen(id: string): void; onSignOut(): void; user: string }) {
  const [more, setMore] = useState(false), box = useRef<HTMLElement>(null), rest = tabs.slice(ON_PHONE), { t } = useWordsFor(role);
  useEffect(() => {
    if (!more) return;
    const out = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setMore(false); };
    document.addEventListener('pointerdown', out);
    document.addEventListener('keydown', out);
    return () => { document.removeEventListener('pointerdown', out); document.removeEventListener('keydown', out); };
  }, [more]);
  const open = (id: string) => { setMore(false); onOpen(id); };
  const button = (t: Tab, className?: string) => (
    <button key={t.id} className={className} aria-current={t.id === current ? 'page' : undefined} aria-label={t.name} onClick={() => open(t.id)}><Icon name={t.icon} /><span>{t.short}</span></button>
  );
  const leave = <button className="leave" aria-label={`${t.signOut} ${user}`} onClick={onSignOut}><Icon name="out" /><span>{t.signOut}</span></button>;
  return (
    <nav className="tabbar dock glass-panel" aria-label="Main" ref={box}>
      {tabs.map((t, n) => button(t, n >= ON_PHONE ? 'extra' : undefined))}
      {leave}
      <button className="more" aria-expanded={more} aria-current={rest.some(t => t.id === current) ? 'page' : undefined} onClick={() => setMore(!more)}><Icon name="more" /><span>{t.more}</span></button>
      {more && <div className="moremenu">{rest.map(t => button(t))}{leave}</div>}
    </nav>
  );
}
