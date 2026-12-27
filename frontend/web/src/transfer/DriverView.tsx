import { useEffect, useMemo, useRef, useState } from "react";
import { transferApi, TransferApiError } from "./api";
import {
  CaseHeader, EtaCard, fmtAge, NextActionBanner, optionLabel, PositionLine,
  SimBadge, useLiveAge,
} from "./components";
import { TransferMap, type MapPin } from "./TransferMap";
import type { CaseOut, DriverStep, Equipment, Lang, OptionsOut } from "./types";

const GPS_MIN_INTERVAL_MS = 3500;

export function DriverView({
  token, options, roads, cases, selectedId, onSelectCase, onRefreshCases, onCaseUpdated, night, lang,
}: {
  token: string;
  options: OptionsOut | null;
  roads: unknown;
  cases: CaseOut[];
  selectedId: string | null;
  onSelectCase: (id: string | null) => void;
  onRefreshCases: () => Promise<void>;
  onCaseUpdated: (c: CaseOut) => void;
  night: boolean;
  lang: Lang;
}) {
  const openCases = useMemo(() => cases.filter((c) => c.status === "open"), [cases]);
  const activeCase = useMemo(
    () => openCases.find((c) => c.id === selectedId) ?? openCases[0] ?? null,
    [openCases, selectedId],
  );
  const liveAge = useLiveAge(activeCase?.position);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [gpsStatus, setGpsStatus] = useState<"off" | "watching" | "denied">("off");
  const [equipMap, setEquipMap] = useState<Partial<Record<Equipment, boolean>>>({});
  const [helpKind, setHelpKind] = useState<"breakdown" | "medical" | "blocked" | "other">("other");
  const [showHelpKinds, setShowHelpKinds] = useState(false);
  const [simRunning, setSimRunning] = useState(false);

  const lastSentAtRef = useRef<number>(0);
  const latestPosRef = useRef<GeolocationPosition | null>(null);

  useEffect(() => {
    if (!activeCase?.equipment_check) {
      const init: Partial<Record<Equipment, boolean>> = {};
      (activeCase?.equipment_needed ?? []).forEach((e) => { init[e.id as Equipment] = true; });
      setEquipMap(init);
    } else {
      setEquipMap(activeCase.equipment_check.items as Partial<Record<Equipment, boolean>>);
    }
  }, [activeCase?.id]);

  // Real GPS watchPosition while driving an active job; flush newest on visibilitychange return from Google Maps.
  const shouldWatchGps = Boolean(
    activeCase && activeCase.status === "open" &&
    activeCase.driver_step && activeCase.driver_step !== "handover_done" &&
    !simRunning,
  );

  useEffect(() => {
    if (!shouldWatchGps || !activeCase || !("geolocation" in navigator)) {
      setGpsStatus("off");
      return;
    }
    const caseId = activeCase.id;
    let cancelled = false;

    const pushPosition = (pos: GeolocationPosition, force = false) => {
      if (cancelled) return;
      const now = Date.now();
      if (!force && now - lastSentAtRef.current < GPS_MIN_INTERVAL_MS) return;
      lastSentAtRef.current = now;
      const ageS = Math.max(0, (now - pos.timestamp) / 1000);
      transferApi.sendPosition(token, caseId, {
        lat: pos.coords.latitude,
        lon: pos.coords.longitude,
        seq: Math.round(pos.timestamp),
        age_s: ageS,
      }).catch(() => { /* transient network issues handled on next tick */ });
    };

    setGpsStatus("watching");
    const watchId = navigator.geolocation.watchPosition(
      (pos) => {
        latestPosRef.current = pos;
        pushPosition(pos);
      },
      () => { if (!cancelled) setGpsStatus("denied"); },
      { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 },
    );

    const onVisibility = () => {
      if (document.visibilityState === "visible" && latestPosRef.current) {
        pushPosition(latestPosRef.current, true);
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      cancelled = true;
      navigator.geolocation.clearWatch(watchId);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [shouldWatchGps, activeCase?.id, token]);

  async function doNavigate(openWin: Window | null) {
    if (!activeCase) { openWin?.close(); return; }
    try {
      const nav = await transferApi.navigation(token, activeCase.id);
      if (openWin) openWin.location.href = nav.google_maps_url;
      else window.open(nav.google_maps_url, "_blank", "noopener");
      setNotice(`Opened navigation to ${nav.hospital.name}${nav.entry_gate ? ` (${nav.entry_gate})` : ""}.`);
    } catch (e) {
      openWin?.close();
      setError((e as TransferApiError).message);
    }
  }

  async function doStep(step: DriverStep) {
    if (!activeCase) return;
    // Open window synchronously before any await so phone browsers allow Google Maps popup.
    const win = step === "on_the_way" ? window.open("about:blank", "_blank") : null;
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await transferApi.step(token, activeCase.id, { step });
      onCaseUpdated(updated);
      if (step === "on_the_way") {
        await doNavigate(win);
      } else if (step === "handover_done") {
        setNotice("Handover done. Trip finished — waiting for next job.");
        setSimRunning(false);
        await onRefreshCases();
      } else {
        setNotice(`Done: ${optionLabel(options?.driver_steps, step, lang)}`);
      }
    } catch (e) {
      win?.close();
      const err = e as TransferApiError;
      setError(err.message);
      if (err.status === 409) await onRefreshCases();
    } finally {
      setBusy(false);
    }
  }

  async function toggleEquip(id: Equipment) {
    if (!activeCase) return;
    const next = { ...equipMap, [id]: !(equipMap[id] ?? true) };
    setEquipMap(next);
    try {
      const updated = await transferApi.equipmentCheck(token, activeCase.id, { items: next });
      onCaseUpdated(updated);
    } catch (e) {
      setError((e as TransferApiError).message);
    }
  }

  async function doHelp(kind = helpKind) {
    if (!activeCase) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.askHelp(token, activeCase.id, { kind });
      onCaseUpdated(updated);
      setShowHelpKinds(false);
      setNotice("Help request sent to the ambulance service.");
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleSim(action: "start" | "stop") {
    if (!activeCase) return;
    try {
      const res = await transferApi.demoDrive(token, activeCase.id, { action, speed: 12, auto_steps: false });
      setSimRunning(res.running);
      setNotice(res.running ? "SIMULATED GPS started." : "SIMULATED GPS stopped.");
    } catch (e) {
      setError((e as TransferApiError).message);
    }
  }

  const pins: MapPin[] = useMemo(() => {
    if (!activeCase) return [];
    const list: MapPin[] = [];
    if (activeCase.sending_hospital) {
      list.push({ id: "send", lat: activeCase.sending_hospital.lat, lon: activeCase.sending_hospital.lon, kind: "sending", label: activeCase.sending_hospital.name, text: "Pickup" });
    }
    if (activeCase.receiving_hospital) {
      list.push({ id: "recv", lat: activeCase.receiving_hospital.lat, lon: activeCase.receiving_hospital.lon, kind: "receiving", label: activeCase.receiving_hospital.name, text: "Hospital" });
    }
    if (activeCase.position) {
      list.push({
        id: "amb",
        lat: activeCase.position.lat,
        lon: activeCase.position.lon,
        kind: "ambulance",
        stale: activeCase.position.stale,
        label: activeCase.ambulance?.id ?? "You",
        text: activeCase.position.stale && liveAge !== null ? `Last seen ${fmtAge(liveAge)}` : "You",
      });
    }
    return list;
  }, [activeCase, liveAge]);

  if (!activeCase) {
    return (
      <div className="t-driver-wrap">
        <div className="t-panel" style={{ textAlign: "center", padding: "2rem 1rem" }}>
          <h2>Waiting for a job</h2>
          <p className="t-muted">You will hear a sound and voice alert when a transfer is assigned.</p>
          <button type="button" onClick={() => void onRefreshCases()}>Refresh jobs</button>
        </div>
      </div>
    );
  }

  const nextStep = activeCase.next_step;
  const nextStepLabel = nextStep ? optionLabel(options?.driver_steps, nextStep, lang) : "";

  return (
    <div className="t-driver-wrap">
      {openCases.length > 1 && (
        <div className="t-row-wrap">
          {openCases.map((c) => (
            <button key={c.id} className="small" aria-pressed={c.id === activeCase.id} onClick={() => onSelectCase(c.id)}>
              {c.patient_code || c.id}
            </button>
          ))}
        </div>
      )}

      {error && <div className="t-banner bad" role="alert">{error}</div>}
      {notice && <div className="t-banner ok" role="status">{notice}</div>}

      <div className="t-panel">
        <NextActionBanner action={activeCase.next_action} role="driver" />
        <CaseHeader c={activeCase} options={options} lang={lang} />

        {activeCase.release?.driver_reminded_at && !activeCase.confirmation?.driver_at && (
          <div className="t-banner bad">
            <strong>Reminder: Hospital confirmed the patient. Tap "Handover done" now.</strong>
          </div>
        )}

        {activeCase.readiness && (
          <div className={`t-banner ${activeCase.readiness.ready ? "ok" : "warn"}`}>
            <strong>Entry gate: {activeCase.readiness.entry_gate || "Check with hospital"}</strong><br />
            {activeCase.readiness.ready
              ? "Hospital is ready."
              : `Still arranging: ${activeCase.readiness.missing_text.map((m) => m[lang] || m.en).join(", ")}`}
          </div>
        )}

        {activeCase.next_action === "wait_for_hospital" ? (
          <div className="t-banner warn">Hospital declined. Wait for a new hospital to be selected before navigating.</div>
        ) : nextStep ? (
          <button
            type="button"
            className="primary t-driver-big-btn"
            disabled={busy}
            onClick={() => doStep(nextStep)}
          >
            {nextStep === "on_the_way" ? `Navigate & ${nextStepLabel}` : nextStepLabel}
          </button>
        ) : null}

        {(nextStep === "reached_patient" || nextStep === "reached_hospital") && (
          <button
            type="button"
            className="accent"
            style={{ width: "100%", minHeight: 52, marginTop: ".5rem" }}
            onClick={() => {
              const win = window.open("about:blank", "_blank");
              void doNavigate(win);
            }}
          >
            Open Google Maps navigation
          </button>
        )}

        <div style={{ marginTop: ".6rem" }}>
          <EtaCard eta={activeCase.eta} position={activeCase.position} compact />
          <div className="t-row-between" style={{ marginTop: ".35rem" }}>
            <PositionLine position={activeCase.position} />
            <span className="t-fine">GPS: {gpsStatus}</span>
          </div>
        </div>
      </div>

      {activeCase.equipment_needed && activeCase.equipment_needed.length > 0 && (
        <div className="t-panel">
          <h3>Equipment check (optional, never blocks)</h3>
          <div className="t-equip-grid">
            {activeCase.equipment_needed.map((eq) => {
              const ok = equipMap[eq.id as Equipment] ?? true;
              return (
                <button
                  key={eq.id}
                  type="button"
                  className={`t-equip-toggle ${ok ? "" : "missing"}`}
                  onClick={() => void toggleEquip(eq.id as Equipment)}
                >
                  <span>{eq.label[lang] || eq.label.en}</span>
                  <strong>{ok ? "✓" : "✕"}</strong>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="t-panel">
        <button
          type="button"
          className="danger t-driver-help-btn"
          disabled={busy}
          onClick={() => void doHelp("other")}
        >
          ⚠ Need help
        </button>
        <div className="t-row-between" style={{ marginTop: ".4rem" }}>
          <button type="button" className="small ghost" onClick={() => setShowHelpKinds(!showHelpKinds)}>
            {showHelpKinds ? "Hide help type" : "Choose help type"}
          </button>
          <span className="t-fine">
            {activeCase.help?.seen_at ? "✓ Service saw your help call" : activeCase.help ? "Help call sent" : ""}
          </span>
        </div>
        {showHelpKinds && (
          <div className="t-row-wrap" style={{ marginTop: ".4rem" }}>
            {(options?.help_kinds ?? []).map((hk) => (
              <button
                key={hk.id}
                type="button"
                className="small warn-btn"
                onClick={() => { setHelpKind(hk.id as typeof helpKind); void doHelp(hk.id as typeof helpKind); }}
              >
                {hk.label[lang] || hk.label.en}
              </button>
            ))}
          </div>
        )}
      </div>

      {pins.length > 0 && <TransferMap roads={roads} pins={pins} night={night} height={240} label="Driver trip map" />}

      <div className="t-panel" style={{ background: "var(--t-surface-2)" }}>
        <div className="t-row-between">
          <SimBadge text="SIMULATED GPS" />
          <div className="t-row-wrap">
            <button type="button" className="small" onClick={() => void toggleSim("start")}>Drive demo</button>
            <button type="button" className="small" onClick={() => void toggleSim("stop")}>Stop</button>
          </div>
        </div>
      </div>
    </div>
  );
}
