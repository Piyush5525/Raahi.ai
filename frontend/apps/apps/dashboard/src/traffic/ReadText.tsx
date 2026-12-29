import { errorText, type LngLat, type ReadReport, type ReaderStatus } from '@raahi/shared';
import { useEffect, useState } from 'react';
import { server } from '../config';
import type { DriverWords } from '../language/driver';
import { HOME } from '../model/engine';
import '../driver/driver.css';

interface Props { t: DriverWords; lang: string; /** The chosen place: the reader looks for roads near it. */ near: LngLat | null; onRead(r: ReadReport, text: string): void }
/** One or two sentences instead of four questions. The reader only fills in the form: the person checks it and sends it. */
export function ReadText({ t, lang, near, onRead }: Props) {
  const [open, setOpen] = useState(false), [text, setText] = useState(''), [state, setState] = useState<ReaderStatus['state'] | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  // asked only when somebody wants it, because asking starts the reader on the server
  useEffect(() => {
    if (!open || state === 'ready') return;
    let over = false, again: ReturnType<typeof setTimeout>;
    const look = () => void server.reader().then(r => { if (over) return; setState(r.state); if (r.state === 'loading') again = setTimeout(look, 3000); }).catch(() => { if (!over) setState('off'); });
    look();
    return () => { over = true; clearTimeout(again); };
  }, [open, state === 'ready']);
  const read = async () => {
    const words = text.trim(), [lon, lat] = near ?? HOME.center;
    if (!words) return;
    setBusy(true); setError('');
    try { onRead(await server.readReport(words, lat, lon), words); } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };
  return (
    <details className="reader" lang={lang} onToggle={e => setOpen(e.currentTarget.open)}>
      <summary>{t.aiTitle}</summary>
      <label>{t.aiLabel}<textarea maxLength={280} value={text} onChange={e => setText(e.target.value)} /></label>
      <p className="soft small">{t.aiHint}</p>
      {state === 'loading' && <div className="working" role="status"><i />{t.aiStarting}</div>}
      {state === 'off' && <p className="note" role="status">{t.aiOff}</p>}
      {error && <p className="err" role="alert">{error}</p>}
      <button type="button" className="main" disabled={busy || state !== 'ready' || !text.trim()} onClick={() => void read()}>{busy ? t.aiReading : t.aiFill}</button>
    </details>
  );
}
