import React, { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./transfer.css";
import {
  loadLang, loadSession, saveLang, saveSession, setUnauthorizedHandler,
  transferApi, TransferApiError,
} from "./api";
import { AuthorityView } from "./AuthorityView";
import { EventFeed, SimBadge } from "./components";
import { DispatcherView } from "./DispatcherView";
import { DriverView } from "./DriverView";
import { useLiveSocket } from "./live";
import { ReceiverView } from "./ReceiverView";
import { SenderView } from "./SenderView";
import type {
  AlertOut, CaseOut, Estimate, Lang, LiveEvent, LoginOut, MeOut,
  OptionsOut, PositionInfo,
} from "./types";

const DEMO_USERS = [
  { name: "sender", role: "Sending hospital" },
  { name: "dispatcher", role: "Ambulance service" },
  { name: "driver", role: "Driver (AMB-01)" },
  { name: "receiver", role: "Receiving hospital" },
  { name: "receiver2", role: "Receiving hospital 2" },
  { name: "authority", role: "Traffic police" },
];

function LoginScreen({ onLogin }: { onLogin: (s: LoginOut) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const s = await transferApi.login({ username: username.trim(), password });
      if (s.role === "operator") {
        setError("The operator account belongs to the old routing demo (/ops/). Use sender, dispatcher, driver, receiver, or authority.");
        return;
      }
      onLogin(s);
    } catch (err) {
      setError((err as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="t-login-wrap">
      <div className="t-login-card">
        <div className="t-row-between" style={{ marginBottom: ".4rem" }}>
          <h1>Raahi.ai — Patient Transfers</h1>
          <SimBadge text="SIMULATED" />
        </div>
        <p className="t-muted">
          Coordinate referrals, ambulance dispatch, hospital readiness, and traffic alerts.
          Demo passwords are in <code>backend\.env</code> (<code>RAAHI_DEMO_PASSWORD_...</code>).
        </p>

        <div className="t-role-quick">
          {DEMO_USERS.map((u) => (
            <button key={u.name} type="button" className="small" onClick={() => setUsername(u.name)}>
              {u.name} <span className="t-muted">({u.role})</span>
            </button>
          ))}
        </div>

        <form onSubmit={submit}>
          <label className="t-field">
            <span>Username</span>
            <input
              name="username"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. sender"
              required
            />
          </label>
          <label className="t-field">
            <span>Password</span>
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          {error && <p className="t-error" role="alert">{error}</p>}
          <button type="submit" className="primary" style={{ width: "100%" }} disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="t-legacy-links">
          <span className="t-muted">Earlier routing demo:</span>
          <a href="/drive/">Driver demo (/drive/)</a>
          <a href="/ops/">Operator dashboard (/ops/)</a>
        </div>
      </div>
    </div>
  );
}

function TransferApp() {
  const [session, setSession] = useState<LoginOut | null>(() => loadSession());
  const [me, setMe] = useState<MeOut | null>(null);
  const [options, setOptions] = useState<OptionsOut | null>(null);
  const [roads, setRoads] = useState<unknown>(null);
  const [cases, setCases] = useState<CaseOut[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<AlertOut[]>([]);
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(null);
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [showEvents, setShowEvents] = useState(false);
  const [soundOn, setSoundOn] = useState(true);
  const [night, setNight] = useState(false);
  const [lang, setLang] = useState<Lang>(() => loadLang());
  const [bootError, setBootError] = useState("");

  const pendingCaseReloadsRef = useRef<Set<string>>(new Set());
  const reloadTimerRef = useRef<number | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = night ? "night" : "day";
  }, [night]);

  const logout = useCallback(() => {
    saveSession(null);
    setSession(null);
    setMe(null);
    setOptions(null);
    setCases([]);
    setAlerts([]);
    setEvents([]);
    setSelectedCaseId(null);
    setSelectedAlertId(null);
    setBootError("");
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const refreshCases = useCallback(async () => {
    if (!session || session.role === "authority") return;
    const res = await transferApi.cases(session.token);
    setCases(res.cases);
    setSelectedCaseId((prev) => (prev && res.cases.some((c) => c.id === prev) ? prev : res.cases[0]?.id ?? null));
  }, [session]);

  const refreshAlerts = useCallback(async (openOnly = true) => {
    if (!session || session.role !== "authority") return;
    const res = await transferApi.alerts(session.token, openOnly);
    setAlerts(res.alerts);
    setSelectedAlertId((prev) => (prev && res.alerts.some((a) => a.id === prev) ? prev : res.alerts[0]?.id ?? null));
  }, [session]);

  const upsertCase = useCallback((updated: CaseOut) => {
    setCases((prev) => {
      const idx = prev.findIndex((c) => c.id === updated.id);
      if (idx === -1) return [updated, ...prev];
      const next = [...prev];
      next[idx] = updated;
      return next;
    });
  }, []);

  const upsertAlert = useCallback((updated: AlertOut) => {
    setAlerts((prev) => {
      const idx = prev.findIndex((a) => a.id === updated.id);
      if (idx === -1) return [updated, ...prev];
      const next = [...prev];
      next[idx] = updated;
      return next;
    });
  }, []);

  // Bootstrap after sign-in
  useEffect(() => {
    if (!session) return;
    let alive = true;
    setBootError("");
    Promise.all([
      transferApi.me(session.token),
      transferApi.options(session.token),
      transferApi.events(session.token, 0),
    ])
      .then(async ([meRes, optRes, evRes]) => {
        if (!alive) return;
        setMe(meRes);
        setOptions(optRes);
        setEvents([...evRes.events].reverse());
        if (meRes.role === "authority") await refreshAlerts(true);
        else await refreshCases();
      })
      .catch((e) => {
        if (!alive) return;
        setBootError((e as TransferApiError).message);
      });

    transferApi.roads(session.token)
      .then((geo) => { if (alive) setRoads(geo); })
      .catch(() => { /* map shows fallback */ });

    return () => { alive = false; };
  }, [session, refreshCases, refreshAlerts]);

  const flushCaseReloads = useCallback(() => {
    if (!session) return;
    const ids = Array.from(pendingCaseReloadsRef.current);
    pendingCaseReloadsRef.current.clear();
    for (const id of ids) {
      transferApi.getCase(session.token, id)
        .then(upsertCase)
        .catch((err) => {
          if ((err as TransferApiError).status === 404) {
            setCases((prev) => prev.filter((c) => c.id !== id));
          }
        });
    }
  }, [session, upsertCase]);

  const liveStatus = useLiveSocket(session?.token ?? null, soundOn, lang, {
    onEvent: (ev) => {
      setEvents((prev) => [ev, ...prev.filter((x) => x.id !== ev.id)].slice(0, 80));
      if (ev.case_id && session?.role !== "authority") {
        pendingCaseReloadsRef.current.add(ev.case_id);
        if (reloadTimerRef.current === null) {
          reloadTimerRef.current = window.setTimeout(() => {
            reloadTimerRef.current = null;
            flushCaseReloads();
          }, 120);
        }
      }
      const alertId = typeof ev.data?.alert_id === "string" ? ev.data.alert_id : null;
      if (alertId && session?.role === "authority") {
        transferApi.alert(session.token, alertId).then(upsertAlert).catch(() => void refreshAlerts(true));
      } else if (session?.role === "authority" && ev.type.startsWith("public_alert_")) {
        void refreshAlerts(true);
      }
    },
    onPosition: (msg: { case_id?: string; alert_id?: string; position: PositionInfo | null; eta: Estimate | null }) => {
      if (msg.case_id) {
        setCases((prev) => prev.map((c) => (c.id === msg.case_id ? { ...c, position: msg.position, eta: msg.eta } : c)));
      }
      if (msg.alert_id) {
        setAlerts((prev) => prev.map((a) => (a.id === msg.alert_id ? { ...a, position: msg.position, eta: msg.eta } : a)));
      }
    },
    onReconnect: () => {
      if (session?.role === "authority") void refreshAlerts(true);
      else void refreshCases();
    },
    onAuthLost: logout,
  });

  if (!session) {
    return (
      <LoginScreen
        onLogin={(s) => {
          saveSession(s);
          setSession(s);
        }}
      />
    );
  }

  const toggleLang = () => {
    const next: Lang = lang === "en" ? "hi" : "en";
    setLang(next);
    saveLang(next);
  };

  return (
    <div className="t-app">
      <header className="t-topbar">
        <div className="t-brand">
          <h1>Raahi.ai</h1>
          <small>
            {session.username} · {session.role.replace(/_/g, " ")}
            {me?.hospital ? ` · ${me.hospital.name}` : ""}
            {me?.ambulance ? ` · ${me.ambulance}` : ""}
          </small>
        </div>
        <div className="t-row-wrap">
          <span className={`t-conn ${liveStatus}`} role="status">
            {liveStatus === "live" ? "● Live" : liveStatus === "connecting" ? "◷ Connecting…" : "✕ Lost — reconnecting"}
          </span>
          <button type="button" onClick={() => setShowEvents((v) => !v)}>Events ({events.length})</button>
          <button type="button" onClick={() => setSoundOn((v) => !v)}>{soundOn ? "Sound: On" : "Sound: Off"}</button>
          <button type="button" onClick={toggleLang}>{lang === "en" ? "EN / हिं" : "हिं / EN"}</button>
          <button type="button" onClick={() => setNight((v) => !v)}>{night ? "Day" : "Night"}</button>
          <button type="button" onClick={logout}>Sign out</button>
        </div>
      </header>

      <div className="t-sim-bar">
        <span>◆ SIMULATED demo data — never use for a real patient. Arrival times are unvalidated estimates.</span>
        {options && !options.hindi_checked && lang === "hi" && (
          <span>Hindi text has not been checked by a person yet.</span>
        )}
      </div>

      {liveStatus === "lost" && (
        <div className="t-banner bad" style={{ margin: ".6rem 1rem 0" }} role="alert">
          Live connection lost. Reconnecting automatically and reloading state…
        </div>
      )}

      <main className="t-main">
        {bootError && <div className="t-banner bad" role="alert">{bootError}</div>}

        {showEvents && (
          <div className="t-panel">
            <div className="t-row-between">
              <h3>Recent live events</h3>
              <button type="button" className="small" onClick={() => setShowEvents(false)}>Close</button>
            </div>
            <EventFeed events={events} lang={lang} />
          </div>
        )}

        {session.role === "sending_hospital" && (
          <SenderView
            token={session.token}
            options={options}
            roads={roads}
            cases={cases}
            selectedId={selectedCaseId}
            onSelectCase={setSelectedCaseId}
            onRefreshCases={refreshCases}
            onCaseUpdated={upsertCase}
            night={night}
            lang={lang}
          />
        )}

        {session.role === "ambulance_service" && (
          <DispatcherView
            token={session.token}
            options={options}
            roads={roads}
            cases={cases}
            selectedId={selectedCaseId}
            onSelectCase={setSelectedCaseId}
            onRefreshCases={refreshCases}
            onCaseUpdated={upsertCase}
            night={night}
            lang={lang}
          />
        )}

        {session.role === "driver" && (
          <DriverView
            token={session.token}
            options={options}
            roads={roads}
            cases={cases}
            selectedId={selectedCaseId}
            onSelectCase={setSelectedCaseId}
            onRefreshCases={refreshCases}
            onCaseUpdated={upsertCase}
            night={night}
            lang={lang}
          />
        )}

        {session.role === "receiving_hospital" && (
          <ReceiverView
            token={session.token}
            options={options}
            roads={roads}
            cases={cases}
            selectedId={selectedCaseId}
            onSelectCase={setSelectedCaseId}
            onRefreshCases={refreshCases}
            onCaseUpdated={upsertCase}
            night={night}
            lang={lang}
          />
        )}

        {session.role === "authority" && (
          <AuthorityView
            token={session.token}
            roads={roads}
            alerts={alerts}
            selectedAlertId={selectedAlertId}
            onSelectAlert={setSelectedAlertId}
            onRefreshAlerts={refreshAlerts}
            onAlertUpdated={upsertAlert}
            night={night}
            lang={lang}
          />
        )}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <TransferApp />
  </React.StrictMode>,
);
