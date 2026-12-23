import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../shared/style.css";
import { api, ApiError, keep, saved, Session } from "../shared/api";
import MapView, { Dot, LatLon, Line } from "../shared/MapView";
import { Badge, Login, Tone } from "../shared/ui";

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

const age = (s: number) => (s < 90 ? `${s} s ago` : s < 5400 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`);
const heading: Record<string, string> = { N: "northbound", NE: "north-eastbound", E: "eastbound", SE: "south-eastbound",
  S: "southbound", SW: "south-westbound", W: "westbound", NW: "north-westbound", unknown: "direction unknown" };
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
  const [notice, setNotice] = useState("");
  const [gates, setGates] = useState<Gate[]>([]);
  const [search, setSearch] = useState("");
  const [gate, setGate] = useState<Gate | null>(null); // the gate shown on the map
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
      if (turn < answered.current) return;
      answered.current = turn;
      setIncidents(list);
      setGates(found);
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
  useEffect(() => { setDetail(null); load(); }, [selected]);
  useEffect(() => { load(); }, [search]);

  const stale = now - fresh > STALE_MS;
  const lines: Line[] = (detail?.segments ?? []).map((s: any) => ({
    coords: s.coords,
    kind: detail.road_state === "closed" ? "closed" : detail.road_state === "partial" ? "partial" : "uncertain",
  }));
  const dots: Dot[] = [
    ...(incidents ?? []).map((i) => ({ at: [i.lat, i.lon] as LatLon, kind: "report" as const, label: `${i.type} on ${i.road}: ${state(i).text}` })),
    ...gates.map((g) => ({ at: [g.lat, g.lon] as LatLon, kind: "gate" as const, label: `${g.label}: ${gateState(g).text}` })),
  ];

  return (
    <div className="ops">
      <header className="bar">
        <h1>Raahi.ai operator</h1>
        <span>{session.username} ({session.role})</span>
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
          <h2>Review queue</h2>
          {incidents === null && !error && <p role="status">Loading…</p>}
          {incidents?.length === 0 && <p className="muted">No reports to review. This does not mean every road is open.</p>}
          <ul className="plain">
            {incidents?.map((i) => (
              <li key={i.id}>
                <button className="card" data-testid="card" aria-current={selected === i.id} onClick={() => { setSelected(i.id); setTab("evidence"); setNotice(""); }}>
                  <Badge {...state(i)} /> <b>{i.priority} priority</b><br />
                  {i.type} on {i.road}, {heading[i.direction]}<br />
                  <span className="muted">{i.sources} source(s) · {age(i.age_s)}{i.conflict ? " · reports conflict" : ""}{i.evidence_requested ? " · evidence requested" : ""}</span>
                </button>
              </li>
            ))}
          </ul>
          <h2>Gates</h2>
          <p className="muted">A mapped gate is not known to be open. Listed: alerts, gates on active routes and marked gates.</p>
          <label>Find a gate by road or place<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} name="gate-search" /></label>
          {gates.length === 0 && <p className="muted">{search ? "No gate matches." : "None to show."}</p>}
          <ul className="plain">
            {gates.map((g) => (
              <li key={g.id} className="card" data-testid="gate" data-gate={g.id} aria-current={gate?.id === g.id}>
                <Badge {...gateState(g)} /> <b>{g.label}</b><br />
                {g.alert && <><b className="error">{g.alert.trips} trip(s) had no confirmed route</b><br /></>}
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
        </section>
        <section className={`map-col ${tab === "map" ? "shown" : ""}`} aria-label="Map">
          <MapView roads={roads} lines={lines} dots={dots} night={night} label="Map of reported places"
            fit={detail?.segments?.length ? { key: detail.id, coords: detail.segments.flatMap((s: any) => s.coords) }
              : gate && !selected ? { key: gate.id, coords: [[gate.lat, gate.lon]] } : undefined} />
        </section>
        <section className={tab === "evidence" ? "shown" : ""} aria-label="Evidence">
          <h2>Evidence</h2>
          {!selected && <p className="muted">Choose an item in the review queue.</p>}
          {selected && !detail && <p role="status">Loading…</p>}
          {detail && <Evidence incident={detail} onAct={(action) => { setNotice(""); setConfirm({ action, incident: detail }); }} />}
        </section>
      </div>
      {confirm && (
        <Confirm {...confirm} token={session.token}
          onClose={(message) => { setConfirm(null); if (message) setNotice(message); load(); }} />
      )}
      {marking && (
        <ConfirmGate {...marking} token={session.token}
          onClose={(message) => { setMarking(null); if (message) setNotice(message); load(); }} />
      )}
    </div>
  );
}

function Evidence({ incident: i, onAct }: { incident: Incident; onAct: (a: Action) => void }) {
  const closed = i.road_state === "closed";
  const none = !i.segments.length;
  const blocked = (a: Action) =>
    a === "reopen" ? !closed : a === "request_evidence" ? false : closed || (none && (a === "closed" || a === "partial"));
  return (
    <div data-testid="evidence">
      <p><Badge {...state(i)} /></p>
      <h3>{i.type} on {i.road}</h3>
      <dl>
        <dt>Direction</dt><dd>{headings(i)}</dd>
        <dt>Age</dt><dd>{age(i.age_s)}</dd>
        <dt>Sources</dt><dd>{i.sources} independent</dd>
        <dt>Priority</dt><dd>{i.priority}</dd>
        <dt>System view</dt><dd>{i.status.replace("_", " ")}</dd>
      </dl>
      {i.conflict && <p className="banner warn">Reports conflict. Check before deciding.</p>}
      {none && <p className="banner warn">No road segment is near this report, so it cannot be closed. Ask for a report that names the road.</p>}
      <h3>Why this priority</h3>
      <ul>{i.priority_reasons.map((r: string) => <li key={r}>{r}</li>)}</ul>
      <h3>Actions</h3>
      <div className="actions">
        {ACTIONS.map((a) => (
          <button key={a.id} className={a.id === "closed" ? "danger" : a.id === "reopen" || a.id === "open" ? "primary" : ""}
            disabled={blocked(a.id)} onClick={() => onAct(a.id)}>{a.label}</button>
        ))}
      </div>
      {closed && <p className="muted">Only Reopen lifts a closure. It never expires.</p>}
      <h3>Linked reports ({i.reports.length})</h3>
      <ul className="plain">
        {i.reports.map((r: any) => (
          <li key={r.report_id} className="card">
            <b>{r.source_type.replace("_", " ")}</b> {r.source_id}: says {r.passability}, {heading[r.direction]}, {age(r.age_s)}
            {r.note && <><br />“{r.note}”</>}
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

function Confirm({ action, incident, token, onClose }: { action: Action; incident: Incident; token: string; onClose: (m?: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const info = ACTIONS.find((a) => a.id === action)!;

  async function publish() {
    setBusy(true);
    try {
      // the version the operator was looking at when the button was pressed, not a newer one
      await api(`/incidents/${encodeURIComponent(incident.id)}/status`, token,
        { action, reason, expected_version: incident.version });
      onClose(`Published: ${info.label} on ${incident.road}.`);
    } catch (x) {
      const e = x as ApiError;
      if (e.status === 409) onClose("Not published: this item changed while you were deciding. Look at it again.");
      else setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} onCancel={() => onClose()} aria-labelledby="confirm-title">
      <h2 id="confirm-title">Publish “{info.label}”?</h2>
      <p>{info.says}</p>
      <dl>
        <dt>Road</dt><dd data-testid="confirm-road">{incident.road}</dd>
        <dt>Direction</dt><dd data-testid="confirm-direction">{headings(incident)}</dd>
        <dt>Segments affected</dt><dd>{incident.segments.length}</dd>
      </dl>
      <label>Reason (required, recorded)<textarea rows={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button onClick={() => onClose()}>Cancel</button>
        <button className="primary" disabled={busy || reason.trim().length < 3} onClick={publish}>Publish</button>
      </div>
    </dialog>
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
