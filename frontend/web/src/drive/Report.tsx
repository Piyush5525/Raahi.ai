import { useEffect, useState } from "react";
import { api, ApiError } from "../shared/api";
import { LatLon } from "../shared/MapView";
import { Words } from "./i18n";
import { along, headingAt, pathLength } from "./sim";

export const MAX_TEXT = 280;
type Point = { name: string; lat: number; lon: number; metres: number };
type Found = { state: "unknown" | "one" | "ask"; words: string; choices: Point[] };
/** What the AI reader made of the text. Nothing in it is sent until the person presses Send. */
type Draft = { text: string; road: Found; place: Found; nearby: Point[] };

const NONE = "none"; // "not named", chosen by the person or because the text names none
const chosen = (f: Found) => (f.state === "one" ? f.choices[0].name : f.state === "ask" ? "" : NONE);
const away = (m: number) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m / 10) * 10} m`);

export default function Report({ t, token, route, position, travelled, onDone }: {
  t: Words; token: string; route: any; position: LatLon | null; travelled: number; onDone: (m: string) => void;
}) {
  const [who, setWho] = useState("");
  const [type, setType] = useState("accident");
  const [pass, setPass] = useState("closed");
  const [where, setWhere] = useState("ahead");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [helper, setHelper] = useState(""); // loading, ready, off or failed
  const [text, setText] = useState("");
  const [reading, setReading] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [road, setRoad] = useState(NONE);
  const [place, setPlace] = useState(NONE);
  const [direction, setDirection] = useState("unknown");
  const [note, setNote] = useState("");

  useEffect(() => {
    let timer = 0, stop = false;
    const ask = () => api("/reports/reader", token).then((r) => {
      if (stop) return;
      setHelper(r.state);
      if (r.state === "loading") timer = window.setTimeout(ask, 2000);
    }).catch(() => { if (!stop) setHelper("failed"); });
    ask();
    return () => { stop = true; clearTimeout(timer); };
  }, [token]);

  async function fill() {
    if (!position) return;
    setReading(true);
    setError("");
    try {
      const out = await api("/reports/read", token, { text, lat: position[0], lon: position[1] });
      const at = { road: chosen(out.road), place: chosen(out.place) };
      setDraft({ text, road: out.road, place: out.place, nearby: out.nearby });
      setType(out.fields.type === "unknown" ? "" : out.fields.type);
      setPass(out.fields.passability === "unknown" ? "unstated" : out.fields.passability);
      setDirection(out.fields.direction);
      setNote(out.fields.note);
      setRoad(at.road);
      setPlace(at.place);
      // a place is chosen for them only if the text names exactly one; a road alone does not say where along it
      setWhere(out.place.state === "one" ? (out.road.state === "one" ? "road" : "place") : "");
    } catch (x) {
      setError((x as ApiError).message);
    }
    setReading(false);
  }

  const roads = draft ? [...draft.road.choices, ...draft.nearby.filter((n) => !draft.road.choices.some((c) => c.name === n.name))] : [];
  const onRoad = roads.find((r) => r.name === road);
  const atPlace = draft?.place.choices.find((p) => p.name === place);
  const further = route ? Math.min(travelled + 500, pathLength(route.coords) - 20) : travelled;
  const spot: LatLon | null = where === "road" ? (onRoad ? [onRoad.lat, onRoad.lon] : null)
    : where === "place" ? (atPlace ? [atPlace.lat, atPlace.lon] : null)
      : where === "ahead" ? (route ? along(route.coords, further) : position)
        : where === "here" ? position : null;
  const missing = !!draft && (!type || !where || !road || !place);
  const heading = route && (where === "ahead" || where === "here") ? headingAt(route.coords, where === "ahead" ? further : travelled) : "unknown";

  // The text names one road, but "ahead" or "here" may be on another. Then the person says which; nothing is guessed.
  const check = !!draft && !!spot && !!road && road !== NONE && (where === "ahead" || where === "here");
  const about = `${road}|${where}`;
  const roadsAt = (p: LatLon) => api(`/reports/roads_at?lat=${p[0]}&lon=${p[1]}&direction=${heading}`, token).then((r) => r.roads as string[]);
  const [at, setAt] = useState<{ about: string; roads: string[] } | null>(null);
  const spotKey = check ? `${about}|${spot![0].toFixed(4)},${spot![1].toFixed(4)}` : "";
  useEffect(() => {
    let stop = false;
    if (spotKey) roadsAt(spot!).then((roads) => { if (!stop) setAt({ about, roads }); })
      .catch((x) => { if (!stop) setError((x as ApiError).message); });
    return () => { stop = true; };
  }, [spotKey]);
  const known = check && at?.about === about ? at.roads : null;
  const other = known && !known.includes(road) ? known[0] ?? "" : null; // "" is a road with no name

  async function send() {
    if (!spot) return;
    setBusy(true);
    try {
      if (check) { // the ambulance has moved on since the last look
        const roads = await roadsAt(spot);
        if (!roads.includes(road)) {
          setAt({ about, roads });
          setBusy(false);
          return;
        }
      }
      await api("/reports", token, { lat: spot[0], lon: spot[1], type, passability: pass === "unstated" ? "unsure" : pass,
        // from typed text, only a direction the writer stated or chose; the plain form takes the route's
        direction: draft ? direction : route ? headingAt(route.coords, where === "ahead" ? further : travelled) : "unknown",
        ...(draft ? { note: note || null, ai_text: draft.text } : {}), stopped_or_passenger: true });
      onDone(t.sent);
    } catch (x) {
      setError(`${t.failed}: ${(x as ApiError).message}`);
      setBusy(false);
    }
  }

  const found = (f: Found) => f.state === "ask" && <span className="warn-text">{(f.choices.length ? t.severalMatch : t.notInMap).replace("{words}", f.words)}</span>;

  return (
    <>
      <h2>{draft ? t.checkReport : t.reportTitle}</h2>
      <p>{t.reportWho}</p>
      <fieldset>
        <label className="check"><input type="radio" name="who" checked={who === "stopped"} onChange={() => setWho("stopped")} />{t.stopped}</label>
        <label className="check"><input type="radio" name="who" checked={who === "passenger"} onChange={() => setWho("passenger")} />{t.passenger}</label>
      </fieldset>

      {(helper === "off" || helper === "failed") && <p className="muted" data-testid="helper-off">{t.helperOff}</p>}
      {helper && helper !== "off" && helper !== "failed" && (
        <section className="helper" aria-label={t.describe}>
          <label>{t.describe}<textarea name="describe" rows={3} maxLength={MAX_TEXT} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <p className="muted">{t.noPatient} {text.length}/{MAX_TEXT}</p>
          {helper === "loading" && <p role="status">{t.helperStarting}</p>}
          {reading && <p role="status">{t.reading}</p>}
          <button className="wide" disabled={helper !== "ready" || reading || !text.trim() || !position} onClick={fill}>{t.fillFrom}</button>
        </section>
      )}
      {draft && <p className="banner info" data-testid="ai-filled">{t.aiFilled}<br />“{draft.text}”</p>}

      {draft && (
        <>
          <label>{t.road}
            <select value={road} onChange={(e) => { setRoad(e.target.value); if (where === "road" && e.target.value === NONE) setWhere(""); }} name="road">
              {!road && <option value="">{t.choose}</option>}
              {roads.map((r) => <option key={r.name} value={r.name}>{r.name}</option>)}
              <option value={NONE}>{t.notNamed}</option>
            </select>
          </label>
          {found(draft.road)}
          <label>{t.nearPlace}
            <select value={place} onChange={(e) => { setPlace(e.target.value); if (where === "place" && e.target.value === NONE) setWhere(""); }} name="place">
              {!place && <option value="">{t.choose}</option>}
              {draft.place.choices.map((p) => <option key={p.name} value={p.name}>{p.name} ({away(p.metres)})</option>)}
              <option value={NONE}>{t.notNamed}</option>
            </select>
          </label>
          {found(draft.place)}
        </>
      )}
      <label>{t.where}
        <select value={where} onChange={(e) => setWhere(e.target.value)} name="where">
          {!where && <option value="">{t.choose}</option>}
          {onRoad && <option value="road">{t.onThatRoad.replace("{road}", onRoad.name).replace("{d}", away(onRoad.metres))}</option>}
          {atPlace && <option value="place">{t.atThatPlace.replace("{place}", atPlace.name)}</option>}
          <option value="ahead">{t.further}</option>
          <option value="here">{t.here}</option>
        </select>
      </label>
      <label>{t.what}
        <select value={type} onChange={(e) => setType(e.target.value)} name="type">
          {!type && <option value="">{t.choose}</option>}
          <option value="accident">{t.accident}</option><option value="breakdown">{t.breakdown}</option>
          <option value="blockage">{t.blockage}</option><option value="congestion">{t.congestion}</option>
          <option value="signal_fault">{t.signalFault}</option><option value="other">{t.other}</option>
        </select>
      </label>
      {draft && (
        <label>{t.direction}
          <select value={direction} onChange={(e) => setDirection(e.target.value)} name="direction">
            {Object.entries(t.directions).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
      )}
      <label>{t.pass}
        <select value={pass} onChange={(e) => setPass(e.target.value)} name="pass">
          {pass === "unstated" && <option value="unstated">{t.pUnstated}</option>}
          <option value="closed">{t.pClosed}</option><option value="partial">{t.pPartial}</option>
          <option value="open">{t.pOpen}</option><option value="unsure">{t.pUnsure}</option>
        </select>
      </label>
      {draft && <label>{t.note}<input type="text" name="note" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>}
      {other !== null && (
        <fieldset data-testid="which-road">
          <legend>{t.whichRoad}</legend>
          <label className="check"><input type="radio" name="which" checked={false} onChange={() => setWhere("road")} />
            {t.whichNamed.replace("{road}", road)}</label>
          <label className="check"><input type="radio" name="which" checked={false}
            onChange={() => setRoad(roads.some((r) => r.name === other) ? other : NONE)} />
            {(where === "ahead" ? t.whichAhead : t.whichHere).replace("{road}", other && other !== "unnamed road" ? other : t.noName)}</label>
        </fieldset>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      {missing && <p className="muted">{t.stillNeeded}</p>}
      <div className="row">
        <button onClick={() => onDone("")}>{t.cancel}</button>
        <button className="primary" disabled={!who || busy || reading || missing || !spot || (check && !known) || other !== null} onClick={send}>{t.send}</button>
      </div>
    </>
  );
}
