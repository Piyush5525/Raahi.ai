import { FormEvent, lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import type { FeatureCollection } from "geojson";
import "../shared/style.css";
import "./gurugram.css";
import { api, ApiError, keep, saved, Session } from "../shared/api";
import { Badge, Login } from "../shared/ui";
import Map2D from "./Map2D";
import { ACCESS, Access, Config, Feature, Hospital, KINDS, Layers, Picked, Preview } from "./marks";

const Map3D = lazy(() => import("./Map3D")); // large: loaded only when somebody opens it
const KEY = "raahi.gurugram";
const Link = ({ to, children }: { to: string | null; children: React.ReactNode }) => (to && /^https?:\/\//.test(to) ? <a href={to} target="_blank" rel="noreferrer">{children}</a> : <>not given</>);
const Yes = ({ value }: { value: boolean }) => <>{value ? "yes" : "no"}</>;

function AccessForm({ session, hospital, kind, features, place, onSaved, onExpired }: {
  session: Session; hospital: Hospital; kind: string; features: Feature[]; place: [number, number] | null; onSaved: (text: string) => void; onExpired: () => void;
}) {
  const now = hospital.access[kind];
  const [form, setForm] = useState({ status: now?.status ?? "unverified", lat: String(now?.lat ?? ""), lon: String(now?.lon ?? ""), label: now?.label ?? "", source: now?.verification_source ?? "",
    verified_on: now?.verified_on ?? "", notes: now?.notes ?? "", from_feature: now?.from_feature ?? null as number | null });
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const set = (more: Partial<typeof form>) => setForm((f) => ({ ...f, ...more }));
  const gates = features.filter((f) => f.kind.includes("gate"));
  async function send(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    const number = (t: string) => (t.trim() === "" ? null : Number(t));
    if ([form.lat, form.lon].some((t) => Number.isNaN(number(t)))) { setError("Latitude and longitude must be numbers."); setBusy(false); return; }
    try {
      const done = await api(`/v1/hospitals/${hospital.hospital_id}/access/${kind}`, session.token,
        { ...form, lat: number(form.lat), lon: number(form.lon), verified_on: form.verified_on || null, source: form.source || null, version: now?.version ?? 0 });
      onSaved(["Saved.", ...done.warnings].join(" "));
    } catch (x) {
      if ((x as ApiError).status === 401) onExpired();
      setError((x as ApiError).message);
    } finally { setBusy(false); }
  }
  return (
    <form onSubmit={send} className="gg-form" aria-label={`Check ${ACCESS[kind]}`}>
      {kind !== "approach_road" && gates.length > 0 && <label>Start from a mapped gate (still has to be checked)
        <select value={form.from_feature ?? ""} onChange={(e) => {
          const g = gates.find((x) => x.id === Number(e.target.value)) as (Feature & { at?: [number, number] }) | undefined;
          set(g?.at ? { from_feature: g.id, lon: String(g.at[0]), lat: String(g.at[1]) } : { from_feature: null });
        }}>
          <option value="">No, I enter the place</option>
          {gates.map((g) => <option key={g.id} value={g.id}>{KINDS[g.kind].name}</option>)}
        </select></label>}
      <div className="row two">
        <label>Latitude<input name="lat" inputMode="decimal" value={form.lat} onChange={(e) => set({ lat: e.target.value, from_feature: null })} /></label>
        <label>Longitude<input name="lon" inputMode="decimal" value={form.lon} onChange={(e) => set({ lon: e.target.value, from_feature: null })} /></label>
      </div>
      <button type="button" disabled={!place} onClick={() => place && set({ lat: place[0].toFixed(6), lon: place[1].toFixed(6), from_feature: null })}>
        {place ? "Use the place I clicked on the map" : "Click the map to choose a place"}</button>
      <label>{kind === "approach_road" ? "Name of the road" : "Name or number on the sign"}<input name="label" maxLength={300} value={form.label} onChange={(e) => set({ label: e.target.value })} /></label>
      <label>Result
        <select name="status" value={form.status} onChange={(e) => set({ status: e.target.value as Access["status"] })}>
          <option value="unverified">Not verified yet</option><option value="verified">Verified</option><option value="rejected">Rejected: not usable</option>
        </select></label>
      <label>How it was checked (role, not a person's name)<input name="source" maxLength={300} value={form.source} onChange={(e) => set({ source: e.target.value })} placeholder="e.g. site visit, emergency desk" /></label>
      <label>Checked on<input name="verified_on" type="date" value={form.verified_on} onChange={(e) => set({ verified_on: e.target.value })} /></label>
      <label>Notes<input name="notes" maxLength={300} value={form.notes} onChange={(e) => set({ notes: e.target.value })} placeholder="e.g. height limit, open hours" /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>Save</button>
      <p className="muted">Saving is written to the audit log. It does not switch ambulance routing on.</p>
    </form>
  );
}

function Info({ session, picked, hospitals, features, place, onFrom, onTo, onChanged, onExpired }: {
  session: Session; picked: Picked; hospitals: Hospital[]; features: Feature[]; place: [number, number] | null;
  onFrom: (id: string) => void; onTo: (id: string) => void; onChanged: () => Promise<void>; onExpired: () => void;
}) {
  const [open, setOpen] = useState(""), [said, setSaid] = useState("");
  const h = picked && "hospital" in picked ? hospitals.find((x) => x.hospital_id === picked.hospital) : undefined;
  const f = picked && "feature" in picked ? features.find((x) => x.id === picked.feature) : undefined;
  useEffect(() => { setOpen(""); setSaid(""); }, [h?.hospital_id]);
  if (f) return (
    <section aria-label="Selected feature">
      <h2>{KINDS[f.kind].name}</h2>
      <Badge tone="uncertain" text="Not verified for ambulances" />
      {f.on_foot_only && <p className="banner warn">For people on foot. Never a place for a vehicle.</p>}
      <dl>
        <dt>Hospital</dt><dd>{f.hospital_name}</dd><dt>Note</dt><dd>{f.notes ?? "none"}</dd><dt>Looked at on</dt><dd>{f.reviewed_on ?? "unknown"}</dd>
        <dt>Routing enabled</dt><dd><Yes value={f.routing_enabled} /></dd><dt>Ambulance access verified</dt><dd><Yes value={f.ambulance_access_verified} /></dd>
        <dt>Source</dt><dd><Link to={f.source}>OpenStreetMap {f.source.split("org/")[1]}</Link></dd>
        {f.road_source && <><dt>Its road or path</dt><dd><Link to={f.road_source}>OpenStreetMap {f.road_source.split("org/")[1]}</Link></dd></>}
      </dl>
      <p className="muted">© OpenStreetMap contributors, ODbL 1.0</p>
    </section>
  );
  if (!h) return <section aria-label="Selected feature"><h2>Nothing selected</h2><p className="muted">Choose a hospital in the list, or a mark on the map.</p></section>;
  return (
    <section aria-label="Selected hospital">
      <h2>{h.name}</h2>
      <Badge tone="uncertain" text="Ambulance access not verified" />
      <div className="row"><button type="button" onClick={() => onFrom(h.hospital_id)}>Set as start</button><button type="button" onClick={() => onTo(h.hospital_id)}>Set as destination</button></div>
      <dl>
        <dt>Address</dt><dd>{h.address}</dd><dt>Campus point</dt><dd>{h.campus.lat}, {h.campus.lon}. {h.campus.note}</dd>
        <dt>Phone as published</dt><dd>{h.contact_phone ?? "not given"} ({h.contact_type})</dd><dt>Emergency phone as published</dt><dd>{h.emergency_phone ?? "not given"}</dd>
        <dt>Service as published</dt><dd>{h.published_service}</dd><dt>Beds</dt><dd>{h.bed_availability}</dd><dt>Accepts transfers</dt><dd>{h.transfer_acceptance}</dd>
        <dt>Ambulance routing</dt><dd>{h.ambulance_routing}</dd><dt>Looked at on</dt><dd>{h.reviewed_on}</dd>
        <dt>Sources</dt><dd><Link to={h.campus_source_url}>place</Link>, <Link to={h.contact_url}>contact</Link>, <Link to={h.service_url}>service</Link></dd>
      </dl>
      <h3>Access for ambulances</h3>
      {said && <p role="status" className="banner info">{said}</p>}
      <ul className="plain gg-access">
        {Object.entries(ACCESS).map(([kind, title]) => {
          const a = h.access[kind];
          return <li key={kind}>
            <strong>{title}</strong>{" "}
            {a ? <Badge tone={a.status === "verified" ? "open" : a.status === "rejected" ? "closed" : "uncertain"} text={a.status === "verified" ? "Verified" : a.status === "rejected" ? "Rejected" : "Not verified"} /> : <span className="muted">not known</span>}
            {a && <div className="muted">{[a.label, a.lat !== null ? `${a.lat}, ${a.lon}` : null, a.verified_on ? `checked ${a.verified_on}: ${a.verification_source}` : null, a.notes].filter(Boolean).join(" · ")}</div>}
            {session.role === "operator" && <button type="button" aria-expanded={open === kind} onClick={() => setOpen(open === kind ? "" : kind)}>{open === kind ? "Close" : "Check or correct"}</button>}
            {open === kind && <AccessForm key={`${kind}${a?.version ?? 0}`} {...{ session, hospital: h, kind, place, onExpired }} features={features.filter((x) => x.hospital_id === h.hospital_id)}
              onSaved={(text) => { setOpen(""); void onChanged().then(() => setSaid(text)); }} />}
          </li>;
        })}
      </ul>
    </section>
  );
}

function App() {
  const [session, setSession] = useState<Session | null>(() => saved(KEY));
  const [data, setData] = useState<{ config: Config; roads: FeatureCollection; hospitals: Hospital[]; features: FeatureCollection } | null>(null);
  const [error, setError] = useState(""), [view, setView] = useState<"2d" | "3d">("2d"), [search, setSearch] = useState(""), [shown, setShown] = useState<string[] | null>(null);
  const [from, setFrom] = useState(""), [to, setTo] = useState(""), [route, setRoute] = useState<Preview | null>(null), [picked, setPicked] = useState<Picked>(null), [place, setPlace] = useState<[number, number] | null>(null);
  const [layers, setLayers] = useState<Layers>({ boundaries: true, buildings: true, access: true });
  const asked = useRef(0);
  const leave = useCallback(() => { keep(KEY, null); setSession(null); setData(null); }, []);
  const fail = useCallback((x: unknown) => { if ((x as ApiError).status === 401) leave(); else setError((x as ApiError).message); }, [leave]);
  const token = session?.token;

  useEffect(() => {
    if (!token) return;
    Promise.all([api<Config>("/v1/map/config", token), api<FeatureCollection>("/v1/map/roads", token), api("/v1/hospitals", token), api<FeatureCollection>("/v1/hospitals/features", token)])
      .then(([config, roads, h, features]) => { setData({ config, roads, hospitals: h.hospitals, features }); setError(""); }).catch(fail);
  }, [token, fail]);
  const again = useCallback(async () => {
    try { const h = await api("/v1/hospitals", token); setData((d) => d && { ...d, hospitals: h.hospitals }); } catch (x) { fail(x); }
  }, [token, fail]);
  useEffect(() => { // search on the server, a moment after the last key
    if (!token || !search.trim()) { setShown(null); return; }
    const wait = setTimeout(() => api(`/v1/hospitals?search=${encodeURIComponent(search)}`, token).then((h) => setShown(h.hospitals.map((x: Hospital) => x.hospital_id))).catch(fail), 250);
    return () => clearTimeout(wait);
  }, [search, token, fail]);
  useEffect(() => {
    const mine = ++asked.current; // an answer for an older choice is not shown
    setRoute(null);
    if (!token || !from || !to || from === to) return;
    api<Preview>(`/v1/routes/preview?origin=${from}&destination=${to}`, token).then((r) => { if (mine === asked.current) { setRoute(r); setError(""); } }).catch((x) => { if (mine === asked.current) fail(x); });
  }, [from, to, token, fail]);
  const features = useMemo(() => (data?.features.features ?? []).map((f) => ({ ...(f.properties as Feature), at: f.geometry.type === "Point" ? f.geometry.coordinates : undefined })) as Feature[], [data]);
  const onPlace = useCallback((lat: number, lon: number) => setPlace([lat, lon]), []);

  if (!session) return <Login title="Raahi.ai Gurugram hospitals" labels={{ name: "User name", password: "Password", go: "Sign in" }} onDone={(s) => { keep(KEY, s); setSession(s); }} />;
  const list = (data?.hospitals ?? []).filter((h) => !shown || shown.includes(h.hospital_id));
  const maps = data && { ...data, layers, from, to, route, picked, onPick: setPicked, onPlace };
  const choice = (label: string, value: string, set: (id: string) => void, other: string) => <label>{label}
    <select aria-label={label} value={value} onChange={(e) => set(e.target.value)}><option value="">Choose a hospital</option>
      {data?.hospitals.map((h) => <option key={h.hospital_id} value={h.hospital_id} disabled={h.hospital_id === other}>{h.name}</option>)}</select></label>;
  return (
    <div className="gg">
      <header className="bar"><h1>Raahi.ai · Gurugram hospitals</h1><span>{session.username}</span><button type="button" onClick={leave}>Sign out</button></header>
      <p className="banner warn">Prototype. No hospital has a verified ambulance entrance, so ambulance routing is off. Do not use for a real patient.</p>
      {error && <p className="banner bad" role="alert">{error}</p>}
      <div className="gg-cols">
        <aside>
          <label>Search hospital<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name, sector or road" /></label>
          <ul className="plain" aria-label="Hospitals">{list.map((h) => <li key={h.hospital_id}>
            <button type="button" className="card" aria-current={!!picked && "hospital" in picked && picked.hospital === h.hospital_id} onClick={() => setPicked({ hospital: h.hospital_id })}><strong>{h.name}</strong><br /><span className="muted">{h.address}</span></button></li>)}</ul>
          {data && !list.length && <p role="status">No hospital found. Only these five in Gurugram are listed.</p>}
          <h2>Route preview</h2>
          {choice("Start", from, setFrom, to)}{choice("Destination", to, setTo, from)}
          <div className="row"><button type="button" disabled={!from && !to} onClick={() => { setFrom(to); setTo(from); }}>Swap</button><button type="button" disabled={!from && !to} onClick={() => { setFrom(""); setTo(""); }}>Clear</button></div>
          {route && <div className="gg-route" role="status" aria-label="Route preview">
            <Badge tone="partial" text="Prototype preview" />
            {route.routes[0] ? <p><strong>{(route.routes[0].distance_m / 1000).toFixed(1)} km</strong>, about {Math.round(route.routes[0].duration_s / 60)} min on calm roads{route.routes.length > 1 ? `. ${route.routes.length - 1} other way shown in grey (2D).` : "."}</p> : <p>No route: {route.why}</p>}
            <p className="muted">{route.label} {route.times}</p>{route.warnings.map((w) => <p key={w}>▲ {w}</p>)}</div>}
          <fieldset><legend>Map layers</legend>
            {([["boundaries", "Hospital boundaries"], ["buildings", "Hospital buildings"], ["access", "Access points"]] as [keyof Layers, string][]).map(([id, title]) =>
              <label key={id} className="check"><input type="checkbox" checked={layers[id]} onChange={(e) => setLayers((l) => ({ ...l, [id]: e.target.checked }))} />{title}</label>)}</fieldset>
          <details><summary>What the marks mean</summary><ul className="plain gg-key">{Object.entries(KINDS).map(([id, k]) => <li key={id}><span className={k.mark ? `gg-mark ${k.shape}` : `gg-area ${id}`} style={{ "--c": k.colour } as any}><span className="sign">{k.mark}</span></span> {k.name}</li>)}</ul></details>
        </aside>
        <main className="map-wrap">
          <div className="gg-tabs" role="group" aria-label="Kind of map"><button type="button" aria-pressed={view === "2d"} onClick={() => setView("2d")}>2D map</button><button type="button" aria-pressed={view === "3d"} onClick={() => setView("3d")}>3D map</button></div>
          {!maps ? <p className="map-note" role="status">Loading…</p> : view === "2d" ? <Map2D {...maps} /> : <Suspense fallback={<p className="map-note" role="status">Loading the 3D map…</p>}><Map3D {...maps} /></Suspense>}
          <p className="credit"><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors, ODbL 1.0</a></p>
        </main>
        <aside><Info {...{ session, picked, features, place, onFrom: setFrom, onTo: setTo, onChanged: again, onExpired: leave }} hospitals={data?.hospitals ?? []} /></aside>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
