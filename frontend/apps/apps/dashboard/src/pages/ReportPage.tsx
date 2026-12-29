import { type LngLat, type PlaceChoice, type ReadReport } from '@raahi/shared';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useMap, useScene } from '../components/CityMap';
import { Card, Cols, Column, useRun, useToast, Zoom } from '../components/ui';
import { server } from '../config';
import { practicePlace } from '../driver/usePractice';
import { fill, useWordsFor } from '../language/driver';
import { ReadText } from '../traffic/ReadText';

type Field = 'kind' | 'pass' | 'way' | 'place' | 'note';
/** A road problem in four short steps: place, type, access, send. It stays unverified until an operator decides, and closes no road by itself. */
export function ReportPage({ role }: { role: string }) {
  const { t, lang } = useWordsFor(role), toast = useToast(), { map } = useMap(), { busy, error, setError, run } = useRun(), driver = role === 'driver';
  const [step, setStep] = useState(0), [at, setAt] = useState<LngLat | null>(null), [kind, setKind] = useState(''), [pass, setPass] = useState(''), [way, setWay] = useState('unknown');
  const [roads, setRoads] = useState<string[] | null>(null), [road, setRoad] = useState(''), [note, setNote] = useState(''), [still, setStill] = useState(!driver);
  // what the reader filled in and nobody has changed since, and the text it came from
  const [byAi, setByAi] = useState<Set<Field>>(new Set()), [aiText, setAiText] = useState(''), [ask, setAsk] = useState<{ words: string; choices: PlaceChoice[]; near: PlaceChoice[] } | null>(null);
  const id = useRef(crypto.randomUUID()), head = useRef<HTMLHeadingElement>(null), first = useRef(true), wanted = useRef('');
  const touched = (f: Field) => setByAi(s => { if (!s.has(f)) return s; const n = new Set(s); n.delete(f); return n; });
  const put = useMemo(() => (p: LngLat) => { wanted.current = ''; setAt(p); setAsk(null); touched('place'); setError(''); }, [setError]);

  // a tap moves the place only while the place is being chosen, so that moving the map later changes nothing
  useScene(useMemo(() => (step === 0 ? { pin: at, onPlace: put } : { pin: at }), [at, step, put]));
  useEffect(() => {
    setRoad(''); setRoads(null);
    if (!at) return;
    let over = false;
    server.roadsAt(at[1], at[0], way).then(r => { if (over) return; setRoads(r); setRoad(r.length === 1 ? r[0] : r.find(x => x === wanted.current) ?? ''); }).catch(() => {});
    return () => { over = true; };
  }, [at, way]);
  useEffect(() => { if (first.current) { first.current = false; return; } head.current?.focus(); }, [step]);

  const here = () => {
    const practice = driver ? practicePlace() : null; // the SIMULATED ambulance of a practice drive stands there, not this device
    if (practice) { put(practice); map.focus(practice, 16); return; }
    if (!('geolocation' in navigator) || !isSecureContext) return setError(t.noPlace);
    navigator.geolocation.getCurrentPosition(p => { const l: LngLat = [p.coords.longitude, p.coords.latitude]; put(l); map.focus(l, 16); }, () => setError(t.placeFail), { enableHighAccuracy: true, timeout: 10000 });
  };
  const go = (n: number) => { setError(''); setStep(n); };
  const next = () => { const bad = [!at && t.firstPlace, !kind && t.firstKind, !pass && t.firstPass][step]; if (bad) return setError(bad); go(step + 1); };

  /** What the reader found goes into the form. What it did not find stays open for the person. */
  const read = (r: ReadReport, text: string) => {
    const f = r.fields, filled = new Set<Field>(), known = (v: string) => v && v !== 'unknown';
    setAiText(text); setAsk(null);
    if (known(f.type)) { setKind(f.type); filled.add('kind'); } else setKind('');
    if (known(f.passability)) { setPass(f.passability); filled.add('pass'); } else setPass('');
    if (known(f.direction)) { setWay(f.direction); filled.add('way'); } else setWay('unknown');
    if (known(f.note)) { setNote(f.note); filled.add('note'); }
    const spot = r.road.state === 'one' ? r.road.choices[0] : r.place.state === 'one' && r.road.state !== 'ask' ? r.place.choices[0] : null;
    const unsure = r.road.state === 'ask' ? r.road : r.place.state === 'ask' ? r.place : null;
    let place = at;
    if (spot) { place = [spot.lon, spot.lat]; wanted.current = r.road.state === 'one' ? spot.name : ''; setAt(place); map.focus(place, 16); filled.add('place'); }
    else if (unsure) { place = null; setAt(null); setAsk({ words: unsure.words, choices: unsure.choices, near: r.nearby }); }
    setByAi(filled);
    go(!place ? 0 : !known(f.type) ? 1 : !known(f.passability) ? 2 : 3);
  };
  const clear = () => { setAt(null); setKind(''); setPass(''); setWay('unknown'); setNote(''); setStill(!driver); setAiText(''); setByAi(new Set()); setAsk(null); setStep(0); };
  const send = () => {
    if (!still) return setError(t.stopFirst);
    void run(async () => {
      const r = await server.report({ lat: at![1], lon: at![0], type: kind, passability: pass, direction: way, ...(road ? { road } : {}), ...(note.trim() ? { note: note.trim() } : {}), ...(aiText ? { ai_text: aiText } : {}), report_id: id.current, stopped_or_passenger: still });
      id.current = crypto.randomUUID();
      toast(r.status === 'duplicate' ? t.already : t.sent);
      clear();
    });
  };

  const pick = (legend: string, all: Record<string, string>, on: string, set: (v: string) => void, field: Field) => (
    <fieldset>
      <legend className="vh">{legend}</legend>
      <div className="pick tall">{Object.entries(all).map(([k, text]) => <button key={k} type="button" aria-pressed={on === k} onClick={() => { set(k); touched(field); setError(''); }}>{text}</button>)}</div>
    </fieldset>
  );
  const place = roads === null ? t.placeIs : roads.length === 1 ? roads[0] : roads.length ? road || t.oneOf : t.noName;
  const tag = (f: Field) => byAi.has(f) && <span className="byai">AI</span>;
  return (
    <Cols title={fill(t.stepOf, { n: step + 1 })}>
      <Column side="right">
        <Card name={t.report} icon="road" fixed>
          <ol className="steps four">{t.rSteps.map((s, i) => <li key={s} className={i <= step ? 'on' : ''} aria-current={i === step ? 'step' : undefined}>{i < step ? <button className="link" onClick={() => go(i)}>{s}</button> : s}</li>)}</ol>
          <h3 className="ask" tabIndex={-1} ref={head}>{t.ask[step]}</h3>
          {aiText && step > 0 && step < 3 && (step === 1 ? !kind : !pass) && <p className="note">{t.aiMissing}</p>}
          {step === 0 && (
            <>
              {ask ? <Unsure ask={ask} t={t} onPick={c => { wanted.current = c.name; setAt([c.lon, c.lat]); setAsk(null); map.focus([c.lon, c.lat], 16); setError(''); }} />
                : <p>{at ? <><b>{place}</b> {tag('place')}<br /><span className="soft small">{t.tapAgain}</span></> : t.tapMap}</p>}
              <button className="plain" onClick={here}>{t.myPlace}</button>
              {roads && roads.length > 1 && <label>{t.whichRoad}<select value={road} onChange={e => setRoad(e.target.value)}><option value="">{t.notSure}</option>{roads.map(r => <option key={r}>{r}</option>)}</select></label>}
              <ReadText t={t} lang={lang} near={at} onRead={read} />
            </>
          )}
          {step === 1 && pick(t.ask[1], t.kind, kind, setKind, 'kind')}
          {step === 2 && (
            <>
              {pick(t.ask[2], t.pass, pass, setPass, 'pass')}
              <label>{t.direction}<select value={way} onChange={e => { setWay(e.target.value); touched('way'); }}>{Object.entries(t.way).map(([k, text]) => <option key={k} value={k}>{text}</option>)}</select></label>
            </>
          )}
          {step === 3 && (
            <>
              {byAi.size > 0 && <p className="note" role="status"><b>{t.aiFilled}</b></p>}
              <dl className="facts">
                <dt>{t.fPlace}</dt><dd>{place} {tag('place')}</dd><dt>{t.fType}</dt><dd>{t.kind[kind]} {tag('kind')}</dd>
                <dt>{t.fAccess}</dt><dd>{t.pass[pass]} {tag('pass')}</dd><dt>{t.fWay}</dt><dd>{t.way[way]} {tag('way')}</dd>
              </dl>
              <label>{t.note}<input maxLength={280} value={note} onChange={e => { setNote(e.target.value); touched('note'); }} /></label>
              {driver && <label className="tick"><input type="checkbox" checked={still} onChange={e => { setStill(e.target.checked); setError(''); }} />{t.stopped}</label>}
              <p className="soft small">{t.unverified}</p>
            </>
          )}
          {error && <p className="err" role="alert">{error}</p>}
          <div className={step ? 'two' : ''}>
            {step > 0 && <button className="plain" onClick={() => go(step - 1)}>{t.back}</button>}
            <button className="main full" disabled={busy} onClick={step < 3 ? next : send}>{step < 3 ? t.forward2 : busy ? t.sending : t.send}</button>
          </div>
        </Card>
      </Column>
      <Zoom />
    </Cols>
  );
}

/** The words fit several places, or none. The person chooses. */
function Unsure({ ask, t, onPick }: { ask: { words: string; choices: PlaceChoice[]; near: PlaceChoice[] }; t: { aiAsk: string; aiNone: string }; onPick(c: PlaceChoice): void }) {
  return (
    <fieldset data-ask="place">
      <legend>{fill(ask.choices.length ? t.aiAsk : t.aiNone, { words: ask.words })}</legend>
      <div className="pick tall">{(ask.choices.length ? ask.choices : ask.near).map((c, n) => <button key={n} type="button" onClick={() => onPick(c)}>{c.name}</button>)}</div>
    </fieldset>
  );
}
