import type { Raw } from '@raahi/shared';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { useToast } from './components/ui';
import { server } from './config';
import { choice } from './language/store';
import { chime, say } from './language/voice';

type Hear = (m: Raw.LiveMessage) => void;
interface Live { up: boolean; hear(f: Hear): () => void }
const Ctx = createContext<Live>({ up: false, hear: () => () => {} });

/** One open line to the server for the whole app. It shows every new message, and speaks the urgent ones, on whatever page the person is. */
export function LiveProvider({ role, children }: { role: string; children: ReactNode }) {
  const toast = useToast(), [up, setUp] = useState(false), ears = useRef(new Set<Hear>()), say2 = useRef(toast), none = role === 'operator';
  say2.current = toast;
  useEffect(() => {
    if (none) return; // the server has no such line for operators: they look at the road reports
    let late: ReturnType<typeof setTimeout> | undefined;
    const stop = server.live(m => {
      ears.current.forEach(f => f(m));
      if (!('text' in m)) return;
      if (m.missed) {
        // many messages may come at once after a gap: one sound for all of them
        if (m.urgent) { clearTimeout(late); late = setTimeout(chime, 300); }
        return;
      }
      say2.current(m.text[choice().lang]);
      if (m.urgent) chime();
      if (m.urgent || role === 'driver') say(m.text);
    }, setUp);
    return () => { clearTimeout(late); stop(); };
  }, [none, role]);
  const hear = useCallback((f: Hear) => { ears.current.add(f); return () => { ears.current.delete(f); }; }, []);
  return <Ctx.Provider value={{ up, hear }}>{children}</Ctx.Provider>;
}
/** Whether the line is open. `f` is told every message. */
export function useLive(f?: Hear) {
  const { up, hear } = useContext(Ctx), latest = useRef(f);
  latest.current = f;
  useEffect(() => hear(m => latest.current?.(m)), [hear]);
  return up;
}
