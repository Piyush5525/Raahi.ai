import { useEffect, useState } from 'react';
import { time, usePoll, useRun, useToast } from '../components/ui';
import { server } from '../config';

/** What this hospital says that it can take now. An empty field stays "not known": it is never sent as a zero. */
export function CapacityPage() {
  const { data, setData, error: bad } = usePoll(() => server.capacity(), 60000, []), [v, setV] = useState<Record<string, string> | null>(null), { busy, error, setError, run } = useRun(), toast = useToast();
  useEffect(() => { if (data && !v) setV(Object.fromEntries(data.needs.map(n => [n.id, data.state === 'current' ? String(data.told?.can[n.id] ?? '') : '']))); }, [data, v]);
  const save = () => { const can: Record<string, number> = {}; for (const [k, t] of Object.entries(v ?? {})) { if (!t.trim()) continue; const n = Number(t); if (!Number.isInteger(n) || n < 0 || n > 500) return setError('Write whole numbers from 0 to 500, or leave a field empty.'); can[k] = n; } void run(async () => { setData(await server.tellCapacity(can)); toast('Saved. Other hospitals see it now.'); }); };
  return <div className="page card"><div className="inner"><h2>What we can take</h2><p>How many patients {data?.hospital ?? 'your hospital'} can take right now. Other hospitals use this when they look for a place. Leave empty what you do not know.</p>{bad && <p className="err" role="alert">{bad}</p>}{!data && !bad && <p role="status">Loading</p>}
    {data && v && <><p><span className={`tag wrap ${data.state === 'current' ? 'good' : 'urgent'}`}>{data.state === 'current' ? `Told at ${time(data.told?.at)}` : data.state === 'too old' ? `Too old: told at ${time(data.told?.at)}, so others see “not known”` : 'Never told: others see “not known”'}</span></p>
      <form className="grid" onSubmit={e => { e.preventDefault(); save(); }}>{data.needs.map(n => <label key={n.id}>{n.label.en}<input inputMode="numeric" placeholder="Not known" maxLength={3} value={v[n.id] ?? ''} onChange={e => { setV({ ...v, [n.id]: e.target.value }); setError(''); }} /></label>)}<div className="foot wide2">{error && <p className="err" role="alert">{error}</p>}<button className="main" disabled={busy}>Tell the others</button></div></form>
      <p className="soft small">It counts for {data.valid_hours} hours, then it is “not known” again. It is no reservation: you still answer each request yourself.</p></>}</div></div>;
}
