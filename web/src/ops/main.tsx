import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../shared/style.css";
import { api, ApiError, keep, saved, Session } from "../shared/api";
import MapView, { Dot, keyPlaces, LatLon, Line } from "../shared/MapView";
import { Badge, Login, Tone } from "../shared/ui";
import { Icon } from "../shared/icons";

const POLL_MS = 2000, STALE_MS = 10000, KEY = "raahi.ops";

type Incident = any;
type Gate = any;
const gateState = (g: Gate): { tone: Tone; text: string } =>
  g.mark === "locked" ? { tone: "closed", text: "Locked" } : g.mark === "open" ? { tone: "open", text: "Open" }
    : g.tagged_locked ? { tone: "closed", text: "Locked (map tag)" } : { tone: "uncertain", text: "Not checked" };
type Action = "request_evidence" | "open" | "partial" | "closed" | "uncertain" | "reopen";
const ACTIONS: { id: Action; label: string; says: string }[] = [
  { id: "request_evidence", label: "Request evidence", says: "Mark that more evidence is needed. Nothing changes for drivers." },
  { id: "open", label: "Open", says: "Record that the road is passable. Warnings for this incident stop." },
  { id: "partial", label: "Partial", says: "Record a partly blocked road. Routes treat it as slow." },
  { id: "closed", label: "Closed", says: "Close this road. No route will use it until it is reopened." },
  { id: "uncertain", label: "Uncertain", says: "Keep it unconfirmed. Drivers are warned; routes do not change." },
  { id: "reopen", label: "Reopen", says: "Lift the closure. Routes may use this road again." },
];

/** What to call the road state. "No restriction" is not the same as knowing it is open. */
function state(i: Incident): { tone: Tone; text: string } {
  if (i.road_state === "closed") return { tone: "closed", text: "Closed" };
  if (i.road_state === "partial") return { tone: "partial", text: "Partial" };
  if (i.road_state === "warning") return { tone: "uncertain", text: i.status === "verified" ? "Uncertain" : "Unverified" };
  if (i.status === "reopened") return { tone: "open", text: "Reopened" };
  if (i.status === "expired") return { tone: "uncertain", text: "No recent news" };
  if (i.status === "withdrawn") return { tone: "uncertain", text: "Withdrawn" };
  // "Open" only when an operator said so: a report that says passable is still just a report
  return i.decision === "open" ? { tone: "open", text: "Open" } : { tone: "uncertain", text: "Unverified" };
}

type Bucket = "review" | "active" | "resolved";
/** Active: a restriction is published. Needs review: unconfirmed news. Resolved: neither. */
const bucket = (i: Incident): Bucket =>
  i.road_state === "closed" || i.road_state === "partial" ? "active" : i.road_state === "warning" ? "review" : "resolved";
const FILTERS: { id: "all" | Bucket; label: string }[] = [{ id: "all", label: "All" }, { id: "review", label: "Needs review" },
  { id: "active", label: "Active" }, { id: "resolved", label: "Resolved" }];
const many = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const upper = (words: string) => words[0].toUpperCase() + words.slice(1);
/** The server's reasons, written properly: "1 independent source(s)" becomes "1 independent source". */
const plural = (words: string) => upper(words.replace(/(\d+)(.*?)\(s\)/, (_, n, rest) => `${n}${rest}${n === "1" ? "" : "s"}`));
const age = (s: number) => (s < 90 ? `${s} s ago` : s < 5400 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`);
const heading: Record<string, string> = { N: "northbound", NE: "north-eastbound", E: "eastbound", SE: "south-eastbound",
  S: "southbound", SW: "south-westbound", W: "westbound", NW: "north-westbound", unknown: "direction unknown" };
type Choice = { road: string; key: string };
/** What the operator has picked, out of what the server offers for this item. */
const picked = (i: Incident, c: Choice) => i.choices?.find((r: any) => r.road === c.road)?.directions.find((d: any) => d.key === c.key);
const wayWords = (key: string) => (key === "both" ? "both directions" : heading[key]);
/** The short question asked before a road is closed or partly closed. */
function question(action: Action, road: string, way: any) {
  const which = way.key === "both" ? "both directions" : way.towards ? `towards ${way.towards}` : heading[way.key];
  const { from, to } = way;
  const where = from && to && from !== to ? (way.key === "both" ? `between ${from} and ${to}` : `from ${from} to ${to}`)
    : from || to ? `near ${from || to}` : "";
  return `${action === "closed" ? "Close" : "Partly blocked:"} ${[road, which, where].filter(Boolean).join(", ")}?`;
}
const headings = (i: Incident) => [...new Set<string>((i.segments ?? []).map((s: any) => heading[s.heading]))].join(" and ") || heading[i.direction];

function App() {
  const [session, setSession] = useState<Session | null>(saved(KEY));
  const [night, setNight] = useState(window.matchMedia("(prefers-color-scheme: dark)").matches);
  useEffect(() => { document.documentElement.dataset.theme = night ? "night" : "day"; }, [night]);
  const sign = (s: Session | null) => { keep(KEY, s); setSession(s); };
  if (!session) {
    return <Login title="Raahi.ai operator sign in" labels={{ name: "Name", password: "Password", go: "Sign in" }} onDone={sign} />;
  }
  if (session.role === "driver") {
    return (
      <main className="login">
        <p role="alert" className="error">A driver account cannot use the operator dashboard.</p>
        <button onClick={() => sign(null)}>Sign out</button>
      </main>
    );
  }
  return <Desk session={session} night={night} onNight={() => setNight(!night)} onOut={() => sign(null)} />;
}

function Desk({ session, night, onNight, onOut }: { session: Session; night: boolean; onNight: () => void; onOut: () => void }) {
  const [incidents, setIncidents] = useState<Incident[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Incident | null>(null);
  const [roads, setRoads] = useState<any>(null);
  const [error, setError] = useState("");
  const [fresh, setFresh] = useState(Date.now());
  const [now, setNow] = useState(Date.now());
  const [tab, setTab] = useState<"queue" | "map" | "evidence">("queue");
  const [confirm, setConfirm] = useState<{ action: Action; incident: Incident } | null>(null);
  const [choice, setChoice] = useState<Choice>({ road: "", key: "" }); // nothing is chosen until the operator does
  const [notice, setNotice] = useState("");
  const [gates, setGates] = useState<Gate[]>([]);
  const [search, setSearch] = useState("");
  const [gate, setGate] = useState<Gate | null>(null); // the gate shown on the map
  const [pane, setPane] = useState<"reports" | "gates">("reports");
  const [filter, setFilter] = useState<"all" | Bucket>("all");
  const [ambulances, setAmbulances] = useState<any[]>([]);
  const [places, setPlaces] = useState<any[]>([]);
  const [marking, setMarking] = useState<{ state: "open" | "locked"; gate: Gate } | null>(null);
  const query = useRef("");
  query.current = search;
  const asked = useRef(0), answered = useRef(0); // a slow old answer must not replace a newer one
  const chosen = useRef<string | null>(null);
  chosen.current = selected;

  const load = useCallback(async () => {
    const turn = ++asked.current;
    try {
      const list = (await api("/incidents", session.token)).incidents as Incident[];
      const id = chosen.current;
      const full = id ? await api(`/incidents/${encodeURIComponent(id)}`, session.token) : null;
      const found = (await api(`/gates?q=${encodeURIComponent(query.current)}`, session.token)).gates as Gate[];
      const moving = (await api("/ops/trips", session.token)).trips as any[];
      if (turn < answered.current) return;
      answered.current = turn;
      setIncidents(list);
      setGates(found);
      setAmbulances(moving);
      if (id && chosen.current === id) setDetail(full);
      setFresh(Date.now());
      setError("");
    } catch (x) {
      const e = x as ApiError;
      if (e.status === 401) return onOut();
      setError(e.status === 0 ? "Offline: cannot reach the server. What you see may be out of date." : e.message);
    }
  }, [session.token]);

  useEffect(() => {
    load();
    const poll = setInterval(load, POLL_MS), tick = setInterval(() => setNow(Date.now()), 1000);
    return () => { clearInterval(poll); clearInterval(tick); };
  }, [load]);
  useEffect(() => {
    if (roads) return;
    api("/map/roads", session.token).then(setRoads).catch(() => setError("The road map could not be loaded."));
  }, [session.token, fresh > 0 && !roads]);
  useEffect(() => {
    api("/hospitals", session.token).then((r) => setPlaces(keyPlaces(r.hospitals))).catch(() => {}); // names only help
  }, [session.token]);
  useEffect(() => { setDetail(null); setConfirm(null); load(); }, [selected]);
  useEffect(() => { load(); }, [search]);

  const stale = now - fresh > STALE_MS;
  // while a closure is being decided, the map, the card and the button all name exactly what has been picked
  const way = confirm && picked(confirm.incident, choice);
  const section = way ?? detail?.section;
  const roadOf = (i: Incident) => (way && i.id === confirm!.incident.id ? choice.road : i.road);
  const wayOf = (i: Incident) => way && i.id === confirm!.incident.id ? wayWords(choice.key)
    : i.chosen ? wayWords(i.chosen.direction) : heading[i.direction];
  const lines: Line[] = [
    ...ambulances.filter((a) => a.coords.length).map((a) => ({ coords: a.coords, kind: "route" as const })),
    ...((way ?? detail)?.segments ?? []).map((s: any) => ({
      coords: s.coords,
      kind: way ? (confirm!.action === "closed" ? "closed" as const : "partial" as const)
        : detail?.road_state === "closed" ? "closed" as const
          : detail?.road_state === "partial" ? "partial" as const : "uncertain" as const,
    })),
  ];
  const dots: Dot[] = [
    ...ambulances.filter((a) => a.position).map((a) => ({ at: [a.position.lat, a.position.lon] as LatLon,
      kind: "ambulance" as const, label: `Ambulance, ${a.driver} (SIMULATED)`, bearing: a.position.heading, upright: true,
      text: `${a.driver} · ${a.gps_ok ? "" : "GPS lost · "}${a.age_s ?? "?"} s old` })),
    ...(section?.arrows ?? []).map((a: any) => ({ at: a.at as LatLon, kind: "arrow" as const,
      label: "Direction of travel", bearing: a.bearing })),
    ...(incidents ?? []).map((i) => ({ at: [i.lat, i.lon] as LatLon, kind: "report" as const, label: `${i.type} on ${roadOf(i)}: ${state(i).text}` })),
    ...gates.map((g) => ({ at: [g.lat, g.lon] as LatLon, kind: "gate" as const, label: `${g.label}: ${gateState(g).text}` })),
  ];

  return (
    <div className="ops">
      <header className="bar">
        <h1>Raahi.ai operator</h1>
        <span>{session.username === session.role ? "" : `${session.username} · `}{session.role[0].toUpperCase() + session.role.slice(1)}</span>
        <span className="row">
          <button onClick={onNight}>{night ? "Day mode" : "Night mode"}</button>
          <button onClick={onOut}>Sign out</button>
        </span>
      </header>
      {error && <p className="banner bad" role="alert">{error}</p>}
      {!error && stale && <p className="banner warn" role="alert">Stale: last updated {Math.round((now - fresh) / 1000)} s ago.</p>}
      {notice && <p className="banner info" role="status">{notice}</p>}
      {gates.some((g) => g.alert) && (
        <p className="banner bad" role="alert" data-testid="gate-alert">
          No confirmed route: locked gate. {gates.filter((g) => g.alert).map((g) => g.label).join("; ")}. Check the gate, then mark it open or locked.
        </p>
      )}
      <div className="tabs" role="tablist" aria-label="Panels">
        {(["queue", "map", "evidence"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
            {t === "queue" ? "Review queue" : t === "map" ? "Map" : "Evidence"}
          </button>
        ))}
      </div>
      <div className="cols">
        <section className={tab === "queue" ? "shown" : ""} aria-label="Review queue">
          <div className="subtabs" role="tablist" aria-label="Lists">
            <button role="tab" aria-selected={pane === "reports"} onClick={() => setPane("reports")}>Reports</button>
            <button role="tab" aria-selected={pane === "gates"} onClick={() => setPane("gates")}>
              Gates{gates.some((g) => g.alert) ? ` (${many(gates.filter((g) => g.alert).length, "alert")})` : ""}
            </button>
          </div>
          {pane === "reports" && (
            <>
              <h2>Review queue</h2>
              <div className="filters" role="group" aria-label="Show">
                {FILTERS.map((f) => (
                  <button key={f.id} aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
                    {f.label} <b>{(incidents ?? []).filter((i) => f.id === "all" || bucket(i) === f.id).length}</b>
                  </button>
                ))}
              </div>
              {incidents === null && !error && <p role="status">Loading…</p>}
              {incidents?.length === 0 && <p className="muted">No reports to review. This does not mean every road is open.</p>}
              <ul className="plain">
                {incidents?.filter((i) => filter === "all" || bucket(i) === filter).map((i) => (
                  <li key={i.id}>
                    <button className="card" data-testid="card" aria-current={selected === i.id} onClick={() => { setSelected(i.id); setTab("evidence"); setNotice(""); }}>
                      <Badge {...state(i)} /> {i.ai_filled && <span className="ai">Filled by AI from your text</span>} <b>{i.priority[0].toUpperCase() + i.priority.slice(1)} priority</b><br />
                      {i.type[0].toUpperCase() + i.type.slice(1)} on {roadOf(i)}, {wayOf(i)}<br />
                      <span className="muted">{many(i.sources, "source")} · {age(i.age_s)}{i.conflict ? " · reports conflict" : ""}{i.evidence_requested ? " · evidence requested" : ""}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
          {pane === "gates" && (
            <>
          <h2>Gates</h2>
          <p className="muted">A mapped gate is not known to be open. Listed: alerts, gates on active routes and marked gates.</p>
          <label>Find a gate by road or place<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} name="gate-search" /></label>
          {gates.length === 0 && <p className="muted">{search ? "No gate matches." : "None to show."}</p>}
          <ul className="plain">
            {gates.map((g) => (
              <li key={g.id} className="card" data-testid="gate" data-gate={g.id} aria-current={gate?.id === g.id}>
                <Badge {...gateState(g)} /> <b>{g.label}</b><br />
                {g.alert && <><b className="error">{many(g.alert.trips, "trip")} had no confirmed route</b><br /></>}
                <span className="muted">{g.restricted ? "tagged private or no access · " : ""}{g.tagged_locked ? "tagged locked · " : ""}{g.on_route ? "on an active route" : "not on an active route"} · map ID {g.id}</span>
                {g.audit.length > 0 && <><br /><span className="muted">{g.audit.at(-1).actor}: {g.audit.at(-1).reason}</span></>}
                <div className="row">
                  <button onClick={() => { setGate(g); setSelected(null); setTab("map"); }}>Show on map</button>
                  <button className="primary" disabled={g.mark === "open"} onClick={() => { setNotice(""); setMarking({ state: "open", gate: g }); }}>Mark open</button>
                  <button className="danger" disabled={g.mark === "locked"} onClick={() => { setNotice(""); setMarking({ state: "locked", gate: g }); }}>Mark locked</button>
                </div>
              </li>
            ))}
          </ul>
            </>
          )}
        </section>
        <section className={`map-col ${tab === "map" ? "shown" : ""}`} aria-label="Map">
          <MapView roads={roads} lines={lines} dots={dots} places={places} night={night} label="Map of reported places"
            fit={detail?.segments?.length ? { key: detail.id, coords: detail.segments.flatMap((s: any) => s.coords) }
              : gate && !selected ? { key: gate.id, coords: [[gate.lat, gate.lon]] }
              // otherwise every ambulance and its route, so that none is cut off at an edge
              : ambulances.some((a) => a.position) ? { key: `trips:${ambulances.map((a) => `${a.id}:${!!a.position}`).join()}`,
                coords: ambulances.flatMap((a) => [...a.coords, ...(a.position ? [[a.position.lat, a.position.lon] as LatLon] : [])]) }
              : undefined} />
        </section>
        <section className={tab === "evidence" ? "shown" : ""} aria-label="Evidence">
          <h2>Evidence</h2>
          {!selected && <p className="muted" data-testid="evidence-hint">Choose a report in the review queue. Its road section, the reports
            behind it and the decision buttons appear here.</p>}
          {selected && !detail && <p role="status">Loading…</p>}
          {detail && !confirm && <Evidence incident={detail} onAct={(action) => { setNotice(""); setChoice({ road: "", key: "" }); setConfirm({ action, incident: detail }); }} />}
          {confirm && (
            <Confirm {...confirm} token={session.token} choice={choice} onChoose={setChoice}
              onClose={(message) => { setConfirm(null); if (message) setNotice(message); load(); }} />
          )}
        </section>
      </div>
      {marking && (
        <ConfirmGate {...marking} token={session.token}
          onClose={(message) => { setMarking(null); if (message) setNotice(message); load(); }} />
      )}
    </div>
  );
}

const STATUS_ICON: Partial<Record<Action, "open" | "partial" | "closed" | "uncertain">> =
  { open: "open", partial: "partial", closed: "closed", uncertain: "uncertain" };
const junction = (name: string | null) => name ?? "an unnamed junction";
const sectionWords = (x: any) => `from ${junction(x.from)} to ${junction(x.to)}, ${x.length_m} m`;

function Evidence({ incident: i, onAct }: { incident: Incident; onAct: (a: Action) => void }) {
  const closed = i.road_state === "closed";
  const none = !i.segments.length;
  const blocked = (a: Action) =>
    a === "request_evidence" ? false : closed || (none && (a === "closed" || a === "partial"));
  return (
    <div data-testid="evidence">
      <p><Badge {...state(i)} /></p>
      <h3>{upper(i.type)} on {i.road}</h3>
      <dl>
        <dt>Direction</dt><dd>{headings(i)}</dd>
        <dt>Age</dt><dd>{age(i.age_s)}</dd>
        <dt>Sources</dt><dd>{i.sources} independent</dd>
        {i.section && <><dt>Section</dt><dd>{sectionWords(i.section)}</dd></>}
        <dt>Priority</dt><dd>{upper(i.priority)}</dd>
        <dt>System view</dt><dd>{upper(i.status.replace("_", " "))}</dd>
      </dl>
      {i.conflict && <p className="banner warn">Reports conflict. Check before deciding.</p>}
      {none && <p className="banner warn">No road segment is near this report, so it cannot be closed. Ask for a report that names the road.</p>}
      <h3>Why this priority</h3>
      <ul>{i.priority_reasons.map((r: string) => <li key={r}>{plural(r)}</li>)}</ul>
      <h3>Actions</h3>
      <div className="actions" data-testid="status-buttons">
        {ACTIONS.filter((a) => a.id in STATUS_ICON).map((a) => (
          <button key={a.id} className="status" disabled={blocked(a.id)} onClick={() => onAct(a.id)}>
            <Icon name={STATUS_ICON[a.id]!} /> {a.label}
          </button>
        ))}
      </div>
      {(closed || i.road_state === "partial") && (
        <button className="wide" onClick={() => onAct("reopen")}>Reopen</button>
      )}
      <button className="wide" disabled={blocked("request_evidence")} onClick={() => onAct("request_evidence")}>Request evidence</button>
      {closed && <p className="muted">Only Reopen lifts a closure. It never expires.</p>}
      <h3>Linked reports ({i.reports.length})</h3>
      <ul className="plain">
        {i.reports.map((r: any) => (
          <li key={r.report_id} className="card">
            <b>{r.source_type.replace("_", " ")}</b> {r.source_id}: says {r.passability}, {heading[r.direction]}, {age(r.age_s)}
            {r.note && <><br />“{r.note}”</>}
            {r.ai_text && <><br /><span className="ai">Filled by AI from your text</span><br />Original text: “{r.ai_text}”</>}
            {r.corrects && <><br /><span className="muted">corrects an earlier report</span></>}
          </li>
        ))}
      </ul>
      {i.possible_matches.length > 0 && <p className="muted">May be the same event as {i.possible_matches.length} other item(s). They are not merged.</p>}
      <h3>Decisions</h3>
      {i.audit.length === 0 && <p className="muted">None yet.</p>}
      <ul>{i.audit.map((a: any) => <li key={a.seq}>{a.actor} ({a.role}): {a.action.replace("_", " ")} — {a.reason}</li>)}</ul>
    </div>
  );
}

function Confirm({ action, incident, token, choice, onChoose, onClose }: { action: Action; incident: Incident; token: string;
  choice: Choice; onChoose: (c: Choice) => void; onClose: (m?: string) => void }) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const info = ACTIONS.find((a) => a.id === action)!;
  const blocks = action === "closed" || action === "partial"; // then a road and a direction must be picked first
  const way = blocks ? picked(incident, choice) : null;
  const section = blocks ? way : incident.section;
  const road = blocks ? choice.road : incident.road;
  // "Reopen" on a partly blocked road records it as open: there is no closure to lift
  const sent = action === "reopen" && incident.road_state !== "closed" ? "open" : action;

  async function publish() {
    setBusy(true);
    try {
      // the version the operator was looking at when the button was pressed, not a newer one
      await api(`/incidents/${encodeURIComponent(incident.id)}/status`, token,
        { action: sent, reason, expected_version: incident.version, ...(way ? { road: choice.road, direction: choice.key } : {}) });
      onClose(`Published: ${info.label} on ${road}.`);
    } catch (x) {
      const e = x as ApiError;
      if (e.status === 409) onClose("Not published: this item changed while you were deciding. Look at it again.");
      else setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div data-testid="confirm" role="group" aria-labelledby="confirm-title" onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
      <h3 id="confirm-title">{way ? question(action, road, way) : blocks ? `${info.label}: which road?` : `Publish “${info.label}”?`}</h3>
      <p>{info.says}</p>
      {blocks && <>
        <fieldset data-testid="pick-road">
          <legend>Road</legend>
          {incident.choices.map((r: any) => (
            <label className="check" key={r.road}><input type="radio" name="road" checked={choice.road === r.road}
              onChange={() => onChoose({ road: r.road, key: "" })} />{r.road}</label>
          ))}
        </fieldset>
        {choice.road && <fieldset data-testid="pick-direction">
          <legend>Direction</legend>
          {incident.choices.find((r: any) => r.road === choice.road).directions.map((d: any) => (
            <label className="check" key={d.key}><input type="radio" name="direction" value={d.key} checked={choice.key === d.key}
              onChange={() => onChoose({ road: choice.road, key: d.key })} />{wayWords(d.key)}{d.towards ? ` (towards ${d.towards})` : ""}</label>
          ))}
        </fieldset>}
      </>}
      {(!blocks || way) && <dl>
        <dt>Road</dt><dd data-testid="confirm-road">{road}</dd>
        <dt>Direction</dt><dd data-testid="confirm-direction">{way ? wayWords(way.key) : headings(incident)}{section?.two_way && !way ? " (both directions)" : ""}</dd>
        {section && <>
          <dt>From</dt><dd data-testid="confirm-from">{junction(section.from)}</dd>
          <dt>To</dt><dd data-testid="confirm-to">{junction(section.to)}</dd>
          <dt>Length</dt><dd data-testid="confirm-length">{section.length_m} m</dd>
          <dt>Active trips</dt><dd data-testid="confirm-trips">{section.trips ? `${many(section.trips, "trip")} on this section` : "none on this section"}</dd>
        </>}
      </dl>}
      <label className="reason">Reason (required, recorded)<textarea rows={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button className={`wide ${action === "closed" ? "destructive" : "primary"}`} data-testid="publish"
        disabled={busy || reason.trim().length < 3 || (blocks && !way)} onClick={publish}>
        {action === "closed" ? (way ? `Close ${road}, ${wayWords(way.key)}` : "Close: choose the road first") : "Publish"}
      </button>
      <button className="wide" onClick={() => onClose()}>Cancel</button>
    </div>
  );
}

function ConfirmGate({ state, gate, token, onClose }: { state: "open" | "locked"; gate: Gate; token: string; onClose: (m?: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const label = state === "open" ? "open" : "locked";

  async function publish() {
    setBusy(true);
    try {
      await api(`/gates/${encodeURIComponent(gate.id)}/status`, token, { state, reason, expected_version: gate.version });
      onClose(`Published: ${gate.label} is ${label}.`);
    } catch (x) {
      const e = x as ApiError;
      if (e.status === 409) onClose("Not published: this gate changed while you were deciding. Look at it again.");
      else setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} onCancel={() => onClose()} aria-labelledby="gate-title">
      <h2 id="gate-title">Mark gate {label}?</h2>
      <p>{state === "open" ? "Routes may use this gate without a warning." : "No route will pass this gate until it is marked open."}</p>
      <dl><dt>Gate</dt><dd data-testid="confirm-road">{gate.label}</dd></dl>
      <label>Reason (required, recorded)<textarea rows={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button onClick={() => onClose()}>Cancel</button>
        <button className="primary" disabled={busy || reason.trim().length < 3} onClick={publish}>Publish</button>
      </div>
    </dialog>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
