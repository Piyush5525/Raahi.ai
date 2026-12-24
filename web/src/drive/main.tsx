import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../shared/style.css";
import { api, ApiError, keep, saved, Session } from "../shared/api";
import MapView, { Dot, keyPlaces, LatLon, Line } from "../shared/MapView";
import { Icon } from "../shared/icons";
import { Login } from "../shared/ui";
import { gateText, hasVoice, Lang, speak, TEXT, Words } from "./i18n";
import Report from "./Report";
import Ticker from "./tick.worker?worker";
import { along, bearing, nearest, pathLength } from "./sim";

const KEY = "raahi.drive", SILENT_MS = 12000;

type Trip = any;
type Screen = "home" | "preview" | "nav" | "report" | "complete" | "preferences";
type Prefs = { lang: Lang; muted: boolean; theme: "auto" | "day" | "night"; speed: number };

const loadPrefs = (): Prefs => ({ lang: "en", muted: false, theme: "auto", speed: 1,
  ...JSON.parse(localStorage.getItem("raahi.prefs") ?? "{}") });
const km = (m: number) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m / 10) * 10} m`);
const minutes = (s: number, unit: string) => `${Math.max(1, Math.round(s / 60))} ${unit}`;
const clock = (inSeconds: number) => new Date(Date.now() + inSeconds * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
const CHANGE_MS = 7000; // how long the old and new routes are shown together
/** How old the bus data used on this route is. Always said, also when there is none. */
function busWords(t: Words, route: any, until?: string) {
  if (route.bus_data_at) {
    const [oldest, newest] = route.bus_data_at.map((at: number) => Math.max(1, Math.round((Date.now() / 1000 - at) / 60)));
    return t.busAge.replace("{a}", oldest === newest ? `${newest}` : `${newest}–${oldest}`);
  }
  return t.noLiveBus.replace("{d}", !until ? "…" : until.startsWith("none") ? t.noBusData : until);
}
/** "roundabout:side:exit number", the number empty when it cannot be counted. */
const verb = (t: Words, action: string) => {
  const [kind, side, exit] = action.split(":");
  if (kind === "roundabout") {
    const nth = t.nth.split(",")[Number(exit) - 1];
    return side === "straight" ? t.rbStraight : nth ? t.rbExit.replace("{nth}", nth) : side === "left" ? t.rbLeft : t.rbRight;
  }
  return action === "left" ? t.turnLeft : action === "right" ? t.turnRight : action === "uturn" ? t.uturn : t.cont;
};
const arrow = (action: string) => {
  const [kind, side] = action.split(":");
  return (kind !== "roundabout" ? action : side === "straight" ? "continue" : side) as "left" | "right" | "uturn" | "continue";
};
const isRotary = (name: string) => /^\s*(rotary|roundabout)\b/i.test(name);
/** "Rotary 14" means nothing to a driver: it is "the roundabout". */
const roadName = (t: Words, name: string) => (isRotary(name) ? t.theRoundabout : name);
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
// the most urgent message bars first; at most two are shown
const URGENCY: Record<string, number> = { no_route: 0, offline: 1, error: 2, offer: 3, route_changed: 4, gps: 5,
  warning: 6, partial: 6, fastest: 7, gate: 8, notice: 9 };
const spokenIds = () => new Set<string>(JSON.parse(sessionStorage.getItem("raahi.spoken") ?? "[]"));

function App() {
  const [session, setSession] = useState<Session | null>(saved(KEY));
  const [prefs, setPrefs] = useState<Prefs>(loadPrefs);
  const t = TEXT[prefs.lang];
  const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const night = prefs.theme === "night" || (prefs.theme === "auto" && dark);
  useEffect(() => {
    localStorage.setItem("raahi.prefs", JSON.stringify(prefs));
    document.documentElement.dataset.theme = night ? "night" : "day";
    document.documentElement.lang = prefs.lang;
  }, [prefs, night]);
  const sign = (s: Session | null) => { keep(KEY, s); setSession(s); };
  if (!session) return <Login title={t.signIn} labels={{ name: t.name, password: t.password, go: t.go }} onDone={sign} />;
  if (session.role !== "driver") {
    return (
      <main className="login">
        <p role="alert" className="error">This screen is for driver accounts.</p>
        <button onClick={() => sign(null)}>{t.signOut}</button>
      </main>
    );
  }
  return <Driver session={session} prefs={prefs} setPrefs={setPrefs} night={night} onOut={() => sign(null)} />;
}

function Driver({ session, prefs, setPrefs, night, onOut }: {
  session: Session; prefs: Prefs; setPrefs: (p: Prefs) => void; night: boolean; onOut: () => void;
}) {
  const t = TEXT[prefs.lang];
  const token = session.token;
  const [screen, setScreen] = useState<Screen>("home");
  const [came, setCame] = useState<Screen>("home");
  const [roads, setRoads] = useState<any>(null);
  const [info, setInfo] = useState<any>(null);
  const [hospitals, setHospitals] = useState<any[] | null>(null);
  const [trip, setTrip] = useState<Trip>(null);
  const [goal, setGoal] = useState<any>(null);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [gpsLost, setGpsLost] = useState(false);
  const [backwards, setBackwards] = useState(false); // the SIMULATED vehicle driving against its route
  const [notice, setNotice] = useState("");
  const [shown, setShown] = useState(""); // the trip and route version the navigation map has drawn
  const [loadFailed, setLoadFailed] = useState(false);

  const current = useRef<Trip>(null); // the newest picture accepted
  const position = useRef<LatLon | null>(null); // as shown and sent: the last one known
  const truth = useRef<LatLon | null>(null); // where the SIMULATED ambulance really is, GPS or not
  const seenAt = useRef<number | null>(null); // when the position the server has was received
  const [, setClock] = useState(0);
  const travelled = useRef(0);
  const driven = useRef<LatLon[] | null>(null); // the last route, to move along if the server takes it away
  const heading = useRef<number | null>(null); // of the movement; unknown until it has moved
  const [change, setChange] = useState<{ old: LatLon[]; version: number } | null>(null); // a route just replaced
  const [overview, setOverview] = useState(false);
  const [menu, setMenu] = useState<"" | "menu" | "end">("");
  const sequence = useRef(Date.now());

  /** Take a picture from the server, unless it is older than what is already on screen. */
  const apply = useCallback((next: Trip) => {
    const now = current.current;
    if (!now || !next?.id || next.id !== now.id) return; // only the trip on screen; a new one is set explicitly
    if (next.revision < now.revision || now.status === "ended" ||
      (next.route && now.route && next.route.version < now.route.version)) return;
    if (next.route && next.route.version !== now.route?.version && position.current) {
      travelled.current = nearest(next.route.coords, truth.current ?? position.current);
    }
    if (next.route && now.route && next.route.version !== now.route.version) {
      setChange({ old: now.route.coords, version: next.route.version });
    }
    current.current = next;
    seenAt.current = next.position_age_s === null || next.position_age_s === undefined ? null : Date.now() - next.position_age_s * 1000;
    setTrip(next);
  }, []);
  (window as any).__apply = apply; // for the browser tests: deliver an old or late message by hand

  useEffect(() => { // tried again until it works
    let stop = false;
    const timers: number[] = [];
    const get = (path: string, take: (data: any) => void) => api(path, token).then((data) => {
      if (!stop) { take(data); setLoadFailed(false); }
    }).catch((e: ApiError) => {
      if (stop) return;
      if (e.status === 401) return onOut();
      setLoadFailed(true);
      timers.push(window.setTimeout(() => get(path, take), 3000));
    });
    get("/map/roads", setRoads);
    get("/map/info", setInfo);
    get("/hospitals", (r) => setHospitals(r.hospitals));
    return () => { stop = true; timers.forEach(clearTimeout); };
  }, [token]);

  useEffect(() => {
    const kept = JSON.parse(sessionStorage.getItem("raahi.trip") ?? "null");
    if (!kept) return;
    api(`/trips/${kept.id}`, token).then((state) => {
      if (state.status !== "active") return sessionStorage.removeItem("raahi.trip");
      const at = state.position ? [state.position.lat, state.position.lon] as LatLon : state.route?.coords[0] ?? null;
      current.current = state;
      position.current = at;
      travelled.current = state.route && at ? nearest(state.route.coords, at) : 0;
      setGoal(kept.goal);
      setTrip(state);
      setScreen(kept.started ? "nav" : "preview");
    }).catch(() => sessionStorage.removeItem("raahi.trip"));
  }, [token]);

  // ---- live updates, reconnecting by itself -------------------------------
  const tripId: string | undefined = trip?.id;
  const active = trip?.status === "active";
  useEffect(() => {
    if (!tripId || !active) return;
    let socket: WebSocket, stop = false, heard = Date.now(), retry: number;
    const open = () => {
      socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/trips/${tripId}/events`);
      socket.onopen = () => socket.send(JSON.stringify({ token }));
      socket.onmessage = (m) => {
        heard = Date.now();
        setOffline(false);
        const data = JSON.parse(m.data);
        if (!data.ping) apply(data);
      };
      socket.onclose = () => {
        if (stop) return;
        setOffline(true);
        retry = window.setTimeout(open, 1500);
      };
    };
    open();
    const watch = window.setInterval(() => { if (Date.now() - heard > SILENT_MS) { setOffline(true); socket.close(); } }, 2000);
    return () => { stop = true; clearInterval(watch); clearTimeout(retry); socket.close(); };
  }, [tripId, active, token]);

  /** The server no longer has this trip: never leave its old route on the screen as if it were current. */
  function lost() {
    sessionStorage.removeItem("raahi.trip");
    current.current = null;
    position.current = null;
    setTrip(null);
    setGoal(null);
    setScreen("home");
    setError(t.tripGone);
  }

  // ---- the simulated ambulance ---------------------------------------------
  const [simRoad, setSimRoad] = useState("");
  const demo = useRef<HTMLDetailsElement>(null);
  const navigating = active && (screen === "nav" || screen === "preferences" || screen === "report");
  useEffect(() => {
    if (!navigating) return;
    let busy = false, last = performance.now();
    const ticker = new Ticker();
    ticker.onmessage = async () => {
      // by the time that has passed, not by the number of ticks, so that a slow tick costs no distance
      const passed = (performance.now() - last) / 1000;
      last = performance.now();
      setClock(last);
      const now = current.current;
      if (busy || !now || now.status !== "active") return;
      const route = now.route;
      if (route) driven.current = route.coords;
      const path = route?.coords ?? (now.alerts.some((a: any) => a.wrong_way) ? driven.current : null);
      if (path && screen !== "report") { // the vehicle stands still while a report is written
        const speed = route ? route.metres / Math.max(route.eta_s, 1) : 8;
        const pace = speed * prefs.speed * passed * (backwards ? -1 : 1);
        const was = travelled.current;
        travelled.current = Math.max(0, Math.min(travelled.current + pace, pathLength(path)));
        truth.current = along(path, travelled.current);
        // along the path only: the jump from the start point onto the road says nothing about where it is heading
        if (!gpsLost) {
          position.current = truth.current;
          heading.current = bearing(along(path, was), position.current) ?? heading.current;
        }
      }
      const at = position.current;
      busy = true;
      try {
        apply(await api(`/trips/${now.id}/location`, token,
          gpsLost ? { seq: ++sequence.current, gps_lost: true } : { seq: ++sequence.current, lat: at?.[0], lon: at?.[1], heading: heading.current }));
        setOffline(false);
      } catch (x) {
        const status = (x as ApiError).status;
        if (status === 0) setOffline(true);
        else if (status === 401) onOut();
        else if (status === 404 || (status === 409 && current.current?.status === "active")) lost();
      } finally {
        busy = false;
      }
    };
    return () => ticker.terminate();
  }, [navigating, screen, gpsLost, backwards, prefs.speed, token]);
  useEffect(() => { if (trip?.route) setBackwards(false); }, [trip?.route?.version]); // a new route: drive it

  useEffect(() => {
    if (!change) return;
    const done = window.setTimeout(() => setChange(null), CHANGE_MS);
    return () => clearTimeout(done);
  }, [change?.version]);

  useEffect(() => {
    if (trip?.arrived && trip.status === "active") finish(true);
  }, [trip?.arrived]);

  // ---- speaking: each alert once, a new route only when the map shows it -----
  const sentence = useCallback((raw: any) => {
    const a = raw.road ? { ...raw, road: roadName(t, raw.road) } : raw;
    const basis = a.last_known ? ` ${t.lastKnown}` : "";
    const span = (seconds: number) => {
      const n = Math.max(1, Math.round(Math.abs(seconds) / 60));
      return n === 1 ? t.minuteOne : t.minuteMany.replace("{n}", String(n));
    };
    const what = (type: string) => ({ accident: t.wAccident, breakdown: t.wBreakdown, blockage: t.wBlockage,
      congestion: t.wCongestion }[type as "accident"] ?? t.wOther);
    if (a.kind === "route_changed") {
      if (a.kept) return t.keptOld + basis;
      if (!a.cause) return t.routeChanged + basis;
      if (a.cause === "closed" || a.cause === "locked_gate") {
        const why = a.cause === "locked_gate" ? t.isLocked.replace("{road}", gateText(a.road, prefs.lang))
          : t.closedAhead.replace("{road}", a.road || t.aRoad);
        const delta = a.delta_s ?? NaN; // left out when it is not known
        const cost = Number.isNaN(delta) ? t.newRouteOnly : Math.round(delta / 60) === 0 ? t.newRouteSame
          : t.newRoute.replace("{d}", (delta > 0 ? t.longer : t.shorter).replace("{n}", span(delta)));
        return `${capital(why)} ${cost}${basis}`;
      }
      const why = a.cause === "traffic" ? t.heavyAhead : a.cause === "accident" ? t.accidentAhead
        : a.cause === "faster" ? t.fasterNow : t.problemAhead;
      // the saving is the difference of the two times as they are shown under the sentence
      const saved = (Math.round(a.old_s / 60) - Math.round(a.new_s / 60)) * 60;
      return `${why} ${t.saves.replace("{n}", span(saved))}${basis}`;
    }
    if (a.kind === "fastest") return a.cause === "traffic" ? t.stillTraffic : t.stillAccident;
    if (a.kind === "no_route") return a.wrong_way ? t.wrongWay : a.locked_gate ? t.lockedGate : a.withdrawn ? t.withdrawn : t.noRoute;
    if (a.kind === "warning") {
      const line = (a.confirmed ? t.confirmedAhead : t.reported).replace("{what}", what(a.type)).replace("{road}", a.road || t.unnamed);
      return a.confirmed && a.assumed_delay_s ? `${line} ${t.assumedDelay.replace("{n}", span(a.assumed_delay_s))}` : line;
    }
    if (a.kind === "partial") return `${t.partialAhead}: ${a.road || t.unnamed}.`;
    if (a.kind === "gate") return `${t.gate}.`;
    if (a.kind === "offer") return t.offer.replace("{min}", String(Math.round((current.current?.offer?.saving_s ?? 0) / 60)));
    return "";
  }, [t, prefs.lang]);
  /** Both times behind a decision, shown under its sentence. */
  const times = (a: any) => a.old_s === undefined ? "" : a.kind === "fastest" ? t.thisTime.replace("{a}", minutes(a.new_s, t.min))
    : t.bothTimes.replace("{a}", minutes(a.old_s, t.min)).replace("{b}", minutes(a.new_s, t.min));
  const announce = useCallback(() => {
    const now = current.current;
    if (!now) return;
    const done = spokenIds();
    for (const a of now.alerts) {
      if (done.has(`${now.id}:${a.id}`)) continue;
      done.add(`${now.id}:${a.id}`);
      speak(sentence(a), prefs.lang, prefs.muted);
    }
    sessionStorage.setItem("raahi.spoken", JSON.stringify([...done]));
  }, [sentence, prefs.lang, prefs.muted]);
  // alerts that do not wait for a new route on the map
  const alertKey = (trip?.alerts ?? []).map((a: any) => a.id).join();
  useEffect(() => {
    const done = spokenIds(); // a new route is left to the map, which speaks once it is on screen
    const waiting = (trip?.alerts ?? []).some((a: any) => a.kind === "route_changed" && !done.has(`${trip.id}:${a.id}`));
    if (screen === "nav" && !waiting) announce();
  }, [alertKey, screen]);

  const turn = trip?.next_turn;
  const turnText = turn ? `${verb(t, turn.action)} ${t.onto} ${roadName(t, turn.road) || t.unnamed}` : t.ahead;
  const near = turn && turn.in_m <= 200;
  // a turn is spoken only once the map shows the route it belongs to, so after "route changed"
  const drawn = trip?.route ? `${trip.id}:${trip.route.version}` : "";
  useEffect(() => {
    if (screen === "nav" && near && drawn && shown === drawn) {
      speak(`${t.inM.replace("{m}", km(turn.in_m))}, ${turnText}.`, prefs.lang, prefs.muted);
    }
  }, [near && drawn && shown === drawn ? `${drawn}:${turn.road}:${turn.action}` : ""]);
  useEffect(() => { if (screen !== "nav") setShown(""); }, [screen]);
  // the driver may not be looking: say when what is on screen can no longer be trusted
  useEffect(() => { if (offline && active) speak(t.offline, prefs.lang, prefs.muted); }, [offline]);
  useEffect(() => { if (gpsLost && active) speak(t.gpsLost, prefs.lang, prefs.muted); }, [gpsLost]);

  async function preview(hospital: any, start: any) {
    setError("");
    try {
      const made = await api("/trips", token, { origin: { lat: start.lat, lon: start.lon }, destination: { lat: hospital.lat, lon: hospital.lon } });
      current.current = made;
      position.current = [start.lat, start.lon];
      truth.current = null;
      heading.current = null;
      setChange(null);
      setOverview(false);
      setMenu(""); // a trip that arrived while the menu was open leaves it open
      travelled.current = 0;
      setGoal(hospital);
      setGpsLost(false);
      setBackwards(false);
      driven.current = null;
      setTrip(made);
      sessionStorage.setItem("raahi.trip", JSON.stringify({ id: made.id, goal: hospital }));
      setScreen("preview");
    } catch (x) {
      setError((x as ApiError).message);
    }
  }

  async function finish(arrived: boolean) {
    const now = current.current;
    if (!now) return setScreen("home");
    try {
      apply(await api(`/trips/${now.id}/end`, token, {}));
      sessionStorage.removeItem("raahi.trip");
      setError("");
      speechSynthesis?.cancel();
      if (arrived) speak(t.arrived, prefs.lang, prefs.muted);
      setScreen(arrived || screen !== "preview" ? "complete" : "home");
    } catch (x) {
      setError((x as ApiError).message);
    }
  }

  async function answer(accept: boolean) {
    try {
      apply(await api(`/trips/${trip.id}/detour`, token, { offer_id: trip.offer.id, accept }));
    } catch (x) {
      setNotice((x as ApiError).status === 409 ? t.offerGone : (x as ApiError).message);
    }
  }

  async function keepOld() {
    try {
      apply(await api(`/trips/${trip.id}/keep`, token, {}));
    } catch (x) {
      setNotice((x as ApiError).message);
    }
  }

  /** SIMULATED traffic, for the demonstration only. */
  async function simulate(level: string) {
    demo.current?.removeAttribute("open"); // out of the way of the map and of what follows
    try {
      apply(await api(`/trips/${trip.id}/demo-traffic`, token, level === "clear" ? { level } : { level, road: simRoad || roadsAhead[0] }));
    } catch (x) {
      setNotice((x as ApiError).message);
    }
  }
  const roadsAhead = [...new Set((trip?.route?.turns ?? []).map((x: any) => x.road).filter((name: string) => name && !isRotary(name)))] as string[];

  const open = (s: Screen) => { setCame(screen); setNotice(""); setScreen(s); };

  const route = trip?.route;
  const changing = screen === "nav" && !!change && route?.version === change.version;
  const lines: Line[] = useMemo(() => [
    ...(changing ? [{ coords: change!.old, kind: "old" as const }] : []),
    ...(route ? [{ coords: route.coords, kind: "route" as const }] : []),
    ...(trip?.offer ? [{ coords: trip.offer.coords, kind: "offer" as const }] : []),
    ...(trip?.closed ?? []).map((coords: LatLon[]) => ({ coords, kind: "closed" as const })),
  ], [trip, changing]);
  // a closure is labelled where it cut the old route, or any closure once there is no route at all
  const onOld = new Set((change?.old ?? []).map((p) => p.join()));
  const marks = (trip?.closed ?? []).filter((c: LatLon[]) => (changing ? c.some((p) => onOld.has(p.join())) : !route)).slice(0, 4);
  const dots: Dot[] = [
    ...marks.map((c: LatLon[]) => ({ at: c[Math.floor(c.length / 2)], kind: "closure" as const, label: t.closedMark, text: t.closedMark })),
    ...(goal ? [{ at: [goal.lat, goal.lon] as LatLon, kind: "goal" as const, label: goal.name, text: goal.name }] : []),
    ...(trip?.gates ?? []).map((g: any) => ({ at: [g.lat, g.lon] as LatLon, kind: "gate" as const, label: gateText(g.label, prefs.lang) })),
    ...(position.current ? [{ at: position.current, kind: "ambulance" as const, label: t.simulated,
      bearing: screen === "nav" || screen === "report" ? heading.current : null }] : []),
  ];
  const places = keyPlaces(hospitals ?? [], goal ? [goal.lat, goal.lon] : undefined);
  const gateNames = (trip?.gates ?? []).map((g: any) => gateText(g.label, prefs.lang)).join("; ");
  const gateList = `${t.gateCount}: ${(trip?.gates ?? []).length}. ${gateNames}.`;
  const lockedOut = (trip?.alerts ?? []).some((a: any) => a.locked_gate);
  // the preview cannot be started without a route, so a locked gate is said there too
  useEffect(() => { if (screen === "preview" && lockedOut) speak(t.lockedPreview, prefs.lang, prefs.muted); }, [screen === "preview" && lockedOut]);
  const following = screen === "nav" && !overview && !changing && position.current
    ? { at: position.current, bearing: heading.current } : null;
  const fit = changing ? { key: `${trip.id}:${change!.version}:change`,
    coords: [...change!.old, ...route.coords, ...dots.filter((d) => d.kind !== "gate").map((d) => d.at)] }
    : route ? { key: `${trip.id}:${route.version}:${overview}`, coords: route.coords }
      : lockedOut ? { key: `${trip.id}:locked`, coords: dots.map((d) => d.at) } : undefined;
  const map = (
    <MapView roads={roads} lines={lines} dots={dots} places={places} night={night} label={t.preview} follow={following} fit={fit}
      stamp={route?.version} onReady={screen === "nav" && route ? () => { announce(); setShown(drawn); } : undefined} />
  );
  const moving = screen === "nav" || screen === "report";
  const offlineNow = offline || loadFailed;
  const bars = [offlineNow && { key: "offline", kind: "offline" }, !!error && { key: "error", kind: "error" },
    gpsLost && screen === "nav" && { key: "gps", kind: "gps" },
    ...(screen === "nav" ? trip?.alerts ?? [] : []).filter((a: any) => a.kind !== "offer").map((a: any) => ({ key: a.id, kind: a.kind })),
    screen === "nav" && !!trip?.offer && { key: "offer", kind: "offer" }, screen === "nav" && !!notice && { key: "notice", kind: "notice" },
  ].filter(Boolean) as { key: string; kind: string }[];
  const top = new Set([...bars].sort((a, b) => URGENCY[a.kind] - URGENCY[b.kind]).slice(0, 2).map((b) => b.key));
  const next = route?.turns?.[1];

  return (
    <div className="phone" data-screen={screen} data-version={route?.version ?? ""}>
      <header className="bar">
        <h1>{t.title}</h1>
        {screen === "nav" && <button aria-label={t.menu} onClick={() => setMenu("menu")}><Icon name="menu" /></button>}
        {!moving && (screen !== "preferences"
          ? <button onClick={() => open("preferences")}>{t.preferences}</button>
          : <button onClick={() => setScreen(came)}>{t.back}</button>)}
      </header>
      <p className="banner sim">{t.simulated}</p>
      {top.has("offline") && <p className="banner bad" role="alert">{t.offline}</p>}
      {top.has("gps") && <p className="banner warn" role="alert">{t.gpsLost}</p>}
      {top.has("error") && <p className="banner bad" role="alert">{error}</p>}
      <div className="body">
        {screen === "home" && <Home t={t} token={token} info={info} listed={hospitals} lang={prefs.lang} onPick={preview} onOut={onOut} />}

        {screen === "preview" && trip && (
          <>
            <h2>{t.preview}: {goal?.name}</h2>
            {trip.alerts.map((a: any) => <p key={a.id} data-testid={`alert-${a.kind}`} className={`banner ${a.kind === "no_route" ? "bad" : "warn"}`}>{a.locked_gate ? `${t.lockedPreview} ${gateNames}.` : sentence(a)}{a.kind === "gate" && ` ${gateList}`}</p>)}
            {map}
            {route ? <Figures t={t} route={route} /> : !trip.alerts.some((a: any) => a.kind === "no_route") && <p className="banner bad" role="alert">{t.noRoute}</p>}
            {trip.message === "already there" && <p className="banner info">{t.arrived}</p>}
            {route && <p className="muted small">{t.sources}: {Object.entries(route.shares as Record<string, number>).map(([k, v]) =>
              `${{ a: t.srcA, b: t.srcB, c: t.srcC, d: t.srcD }[k[0] as "a"]} ${Math.round(v * 100)}%`).join(", ")}. {info && `${t.busData}: ${String(info.bus_data_until).startsWith("none") ? t.noBusData : info.bus_data_until}.`}{route.limited_data && ` ${t.limited}.`} {busWords(t, route, info?.bus_data_until)}.</p>}
            <div className="controls">
              <button className="primary wide" data-testid="start" disabled={!route} onClick={() => {
                sessionStorage.setItem("raahi.trip", JSON.stringify({ id: trip.id, goal, started: true }));
                setScreen("nav");
              }}>{t.startNav}</button>
              <button className="wide" onClick={() => finish(false)}>{t.cancel}</button>
            </div>
          </>
        )}

        {screen === "nav" && trip && (
          <>
            <div className={changing ? "turn while-changing" : "turn"} role="status">
              {turn && route && <Icon name={arrow(turn.action)} size={56} />}
              <div>
                {turn && route && <span className="turn-distance">{km(turn.in_m)}</span>}
                <strong data-testid="turn">{!route ? t.waiting : turn
                  ? <><span className="turn-verb">{verb(t, turn.action)} {prefs.lang === "en" ? `${t.onto} ` : ""}</span>{roadName(t, turn.road) || t.unnamed}</> : turnText}</strong>
                {route && next && <span className="then">{t.then} <Icon name={arrow(next.action)} size={20} /> {roadName(t, next.road) || t.unnamed}</span>}
              </div>
            </div>
            <div className="stage">
              {map}
              <div className="over-top" aria-live="assertive">
                {trip.alerts.filter((a: any) => a.kind !== "offer" && top.has(a.id)).sort((a: any, b: any) => URGENCY[a.kind] - URGENCY[b.kind]).map((a: any) => (
                  <div key={a.id} className={`banner ${a.kind === "no_route" ? "bad" : a.kind === "route_changed" || a.kind === "fastest" ? "info" : "warn"}`}>
                    <p data-testid={`alert-${a.withdrawn ? "withdrawn" : a.kind}`}>
                      {(a.kind === "warning" || a.kind === "partial") && <><Icon name={a.kind === "partial" ? "partial" : "report"} size={20} /> </>}{sentence(a)}
                      {a.kind === "gate" && ` ${gateList}`}{a.locked_gate && ` ${gateNames}.`}
                    </p>
                    {times(a) && <p className="times" data-testid="times">{times(a)}</p>}
                    {a.keep_old && <button onClick={keepOld}>{t.keepOld}</button>}
                  </div>
                ))}
                {trip.offer && top.has("offer") && (
                  <div className="banner info" data-testid="offer" role="alertdialog" aria-label={t.accept}>
                    <p>{t.offer.replace("{min}", String(Math.round(trip.offer.saving_s / 60)))}</p>
                    {times(trip.offer) && <p className="times">{times(trip.offer)}</p>}
                    {trip.offer.gates?.length > 0 && <p>{t.gate}.</p>}
                    <div className="row">
                      <button className="primary" onClick={() => answer(true)}>{t.accept}</button>
                      <button onClick={() => answer(false)}>{t.reject}</button>
                    </div>
                  </div>
                )}
                {top.has("notice") && <p className="banner info" role="status">{notice}</p>}
              </div>
              <div className="over-bottom" style={changing ? { display: "none" } : undefined}>
                <details className="demo" ref={demo}>
                  <summary><span>{t.demo}{gpsLost && <b className="error">{t.gpsIsOff}</b>}</span></summary>
                  <button onClick={() => setGpsLost(!gpsLost)}>{gpsLost ? t.gpsOn : t.gpsOff}</button>
                  <button onClick={() => setBackwards(!backwards)} aria-pressed={backwards}>{backwards ? t.simRight : t.simWrong}</button>
                  <fieldset data-testid="sim-traffic">
                    <legend>{t.simTraffic}</legend>
                    <select aria-label={t.road} value={simRoad} onChange={(e) => setSimRoad(e.target.value)}>
                      {roadsAhead.map((name) => <option key={name} value={name}>{name}</option>)}
                    </select>
                    <button disabled={!roadsAhead.length} onClick={() => simulate("slow")}>{t.slow}</button>
                    <button disabled={!roadsAhead.length} onClick={() => simulate("heavy")}>{t.heavy}</button>
                    <button onClick={() => simulate("clear")}>{t.clear}</button>
                  </fieldset>
                </details>
                <button className="chip" aria-pressed={overview} onClick={() => setOverview(!overview)}>
                  <Icon name={overview ? "follow" : "overview"} size={20} /> {overview ? t.follow : t.overview}
                </button>
              </div>
            </div>
            {route && (
              <div className={changing ? "tripbar while-changing" : "tripbar"}>
                <div><b data-testid="eta">{minutes(route.eta_s, t.min)}</b><span>{t.eta}</span></div>
                <div><b data-testid="arrival">{clock(route.eta_s)}</b><span>{t.arrive}</span></div>
                <div><b data-testid="distance">{km(route.metres)}</b><span>{t.distance}</span></div>
              </div>
            )}
            {route && <p className="fine">{t.estimateShort}{route.limited_data && <span data-testid="limited"> · {t.limited}</span>}
              <span data-testid="bus-age"> · {busWords(t, route, info?.bus_data_until)}</span>
              {seenAt.current !== null && <span data-testid="age"> · {t.positionAge.replace("{n}", String(Math.max(0, Math.round((Date.now() - seenAt.current) / 1000))))}</span>}</p>}
            <div className={changing ? "row controls while-changing" : "row controls"}>
              <button onClick={() => setPrefs({ ...prefs, muted: !prefs.muted })} aria-pressed={prefs.muted}>
                <Icon name={prefs.muted ? "muted" : "sound"} /> {prefs.muted ? t.unmute : t.mute}
              </button>
              <button onClick={() => open("report")}><Icon name="report" /> {t.report}</button>
            </div>
            {menu && <TripMenu t={t} step={menu} onStep={setMenu} onEnd={() => { setMenu(""); finish(false); }} />}
          </>
        )}

        {screen === "report" && (
          <Report t={t} token={token} route={route} position={position.current} travelled={travelled.current}
            onDone={(message) => { setNotice(message); setScreen("nav"); }} />
        )}

        {screen === "complete" && (
          <>
            <h2>{t.ended}</h2>
            {trip?.arrived && <p>{t.arrived}</p>}
            <p className="muted">{t.tripInfo}</p>
            <button className="primary" onClick={() => { current.current = null; setTrip(null); setGoal(null); position.current = null; setScreen("home"); }}>{t.newTrip}</button>
          </>
        )}

        {screen === "preferences" && <Preferences t={t} prefs={prefs} setPrefs={setPrefs} />}
      </div>
    </div>
  );
}

function Figures({ t, route }: { t: Words; route: any }) {
  return (
    <>
      <div className="figures">
        <div>{t.distance}<b data-testid="distance">{km(route.metres)}</b></div>
        <div>{t.eta}<b data-testid="eta">{minutes(route.eta_s, t.min)}</b>
          <span className="muted">{t.etaRange} {minutes(route.eta_low_s, t.min)} – {minutes(route.eta_high_s, t.min)}</span></div>
      </div>
      <p className="muted">{t.estimate}.</p>
    </>
  );
}

/** A heading and its list; doubtful entries are folded away unless they are what was searched for. */
function Group({ title, apart, open, children }: { title: string; apart?: boolean; open: boolean; children: React.ReactNode }) {
  return apart
    ? <details className="apart" open={open || undefined}><summary>{title}</summary>{children}</details>
    : <section aria-label={title}><h2>{title}</h2>{children}</section>;
}

/** Ending a trip takes two taps: the menu, then an answer to "are you sure". */
function TripMenu({ t, step, onStep, onEnd }: { t: Words; step: "menu" | "end"; onStep: (s: "" | "menu" | "end") => void; onEnd: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} onCancel={() => onStep("")} aria-label={t.menu}>
      {step === "menu" ? (
        <>
          <button className="danger wide" onClick={() => onStep("end")}>{t.end}</button>
          <button className="wide" onClick={() => onStep("")}>{t.close}</button>
        </>
      ) : (
        <>
          <p><b>{t.endQuestion}</b></p>
          <button className="primary wide" onClick={() => onStep("")}>{t.keepDriving}</button>
          <button className="danger wide" onClick={onEnd}>{t.endYes}</button>
        </>
      )}
    </dialog>
  );
}

function Home({ t, token, info, listed, lang, onPick, onOut }: {
  t: Words; token: string; info: any; listed: any[] | null; lang: Lang; onPick: (h: any, start: any) => void; onOut: () => void;
}) {
  const [query, setQuery] = useState("");
  const [start, setStart] = useState("north");
  const [near, setNear] = useState<{ start: string; hospitals: any[] } | null>(null);
  const origin = info?.starts.find((s: any) => s.id === start);
  useEffect(() => {
    if (!origin) return;
    let stop = false;
    api(`/hospitals?lat=${origin.lat}&lon=${origin.lon}`, token)
      .then((r) => { if (!stop) setNear({ start, hospitals: r.hospitals }); })
      .catch(() => { if (!stop) setNear({ start, hospitals: listed ?? [] }); }); // without distances, still usable
    return () => { stop = true; };
  }, [origin?.lat, origin?.lon, !!listed]);
  const found = (near?.start === start ? near!.hospitals : [])
    .filter((h) => [h.name, ...(h.also ?? [])].some((n) => n.toLowerCase().includes(query.trim().toLowerCase())));
  // AIIMS Emergency is first of the main ones; the rest stay nearest first
  const main = found.filter((h) => h.main !== undefined && h.kind !== "check").sort((a, b) => Number(b.main === 0) - Number(a.main === 0));
  const groups = [
    { title: t.mainHospitals, items: main },
    { title: t.hospitals, items: found.filter((h) => h.main === undefined && h.kind !== "clinic" && h.kind !== "check").slice(0, 8) },
    { title: t.clinics, items: found.filter((h) => h.kind === "clinic").slice(0, 4) },
    { title: t.needsChecking, items: found.filter((h) => h.kind === "check"), apart: true, locked: true },
  ].filter((g) => g.items.length);
  const away = (h: any) => h.metres !== undefined ? `${km(h.metres)} · ${t.about.replace("{t}", minutes(h.eta_s, t.min))}`
    : h.straight_m !== undefined ? t.straight.replace("{d}", km(h.straight_m)) : "";
  return (
    <>
      <label>{t.search}<input type="search" value={query} onChange={(e) => setQuery(e.target.value)} name="search" /></label>
      <label>{t.startFrom}
        <select value={start} onChange={(e) => setStart(e.target.value)} name="start">
          {info?.starts.map((s: any) => <option key={s.id} value={s.id}>{s[lang]}</option>)}
        </select>
      </label>
      {near?.start !== start && <p role="status">{t.loading}</p>}
      {near?.start === start && !found.length && <p className="muted">{t.noMatch}</p>}
      {groups.map((group, g) => (
        <Group key={group.title} title={group.title} apart={group.apart} open={!!query.trim()}>
          <div className="list">
            {group.locked && <p className="muted">{t.cannotChoose}</p>}
            {group.items.map((h, n) => (
              <button key={`${h.name}${h.lat}`} disabled={!origin || group.locked} onClick={() => onPick(h, origin)}
                aria-labelledby={`h${g}-${n}`} aria-describedby={`d${g}-${n}`}>
                <span id={`h${g}-${n}`}>{h.name}</span>
                <span className="muted" id={`d${g}-${n}`}>{away(h)}</span>
              </button>
            ))}
          </div>
        </Group>
      ))}
      <p className="muted">{t.hospitalNote}</p>
      <button onClick={onOut}>{t.signOut}</button>
    </>
  );
}

function Preferences({ t, prefs, setPrefs }: { t: Words; prefs: Prefs; setPrefs: (p: Prefs) => void }) {
  return (
    <>
      <h2>{t.preferences}</h2>
      <label>{prefs.lang === "hi" ? "भाषा / Language" : "Language / भाषा"}
        <select name="lang" value={prefs.lang} onChange={(e) => setPrefs({ ...prefs, lang: e.target.value as Lang })}>
          <option value="en">English</option><option value="hi">हिन्दी</option>
        </select>
      </label>
      {prefs.lang === "hi" && <p className="banner warn">{t.review}{!hasVoice("hi") && ` ${t.noHindi}`}</p>}
      <label>{t.voice}
        <select name="voice" value={prefs.muted ? "off" : "on"} onChange={(e) => setPrefs({ ...prefs, muted: e.target.value === "off" })}>
          <option value="on">{t.on}</option><option value="off">{t.off}</option>
        </select>
      </label>
      <label>{t.theme}
        <select name="theme" value={prefs.theme} onChange={(e) => setPrefs({ ...prefs, theme: e.target.value as Prefs["theme"] })}>
          <option value="auto">{t.auto}</option><option value="day">{t.day}</option><option value="night">{t.night}</option>
        </select>
      </label>
      <label>{t.simSpeed}
        <select name="speed" value={prefs.speed} onChange={(e) => setPrefs({ ...prefs, speed: Number(e.target.value) })}>
          {[1, 4, 10].map((s) => <option key={s} value={s}>{s}×</option>)}
        </select>
      </label>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
