import { Facts } from '../components/ui';
import { since, useWords } from '../language/driver';
import { useShare } from '../share';

/** On and off for sharing the place, and honestly what happens with it. */
export function ShareCard() {
  const s = useShare(), { t } = useWords(), on = s.state !== 'off', [head, text] = t.share[s.state], late = s.sentAt > 0 && (Date.now() - s.sentAt) / 1000;
  if (!s.usable) return null;
  return (
    <section className="card" aria-label={t.gps} data-share-state={s.state}>
      <div className="cardhead">
        <span className="tile live" data-on={s.state === 'on'} />
        <div><h2>{t.gps}</h2><p role="status">{head}</p></div>
        <button className="switch" role="switch" aria-checked={on} aria-label={t.gps} onClick={on ? s.stop : s.start}><i /></button>
      </div>
      <p className="small">{text}</p>
      {on && <Facts rows={[[t.lastSent, late === false ? t.nothingYet : since(t, late)], [t.accuracy, s.fix?.accuracy_m ? `${Math.round(s.fix.accuracy_m)} ${t.metres}` : null]]} />}
      {s.error && <p className="err" role="alert">{s.error}</p>}
      {(s.state === 'denied' || s.state === 'nowhere') && <button className="plain" onClick={s.start}>{t.again}</button>}
      {on && <p className="soft small">{t.keepOpen}</p>}
    </section>
  );
}
