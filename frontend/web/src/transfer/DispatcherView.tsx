import { useEffect, useMemo, useState } from "react";
import { transferApi, TransferApiError } from "./api";
import {
  AuditView, AveragesView, CaseHeader, EtaCard, fmtAge, fmtStepName, fmtTime,
  NextActionBanner, optionLabel, PositionLine, PrivacyNote, SimBadge,
  TimelineView, useLiveAge,
} from "./components";
import { TransferMap, type MapPin } from "./TransferMap";
import type {
  AuditRow, AveragesOut, CaseOut, FleetAmbulance, FreeAmbulance, Lang,
  OptionsOut, TimelineOut,
} from "./types";

export function DispatcherView({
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
  const [tab, setTab] = useState<"open" | "waiting" | "all" | "fleet" | "times">("open");
  const [fleet, setFleet] = useState<FleetAmbulance[]>([]);
  const [free, setFree] = useState<FreeAmbulance[]>([]);
  const [replaceMode, setReplaceMode] = useState(false);
  const [replaceReason, setReplaceReason] = useState("");
  const [basicAmb, setBasicAmb] = useState<FreeAmbulance | null>(null);
  const [basicReason, setBasicReason] = useState("");
  const [freeReason, setFreeReason] = useState("");
  const [timeline, setTimeline] = useState<TimelineOut | null>(null);
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [averages, setAverages] = useState<AveragesOut | null>(null);
  const [simSpeed, setSimSpeed] = useState(15);
  const [simAutoSteps, setSimAutoSteps] = useState(true);
  const [simRunning, setSimRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const filtered = useMemo(() => {
    if (tab === "open") return cases.filter((c) => c.status === "open");
    if (tab === "waiting") return cases.filter((c) => c.status === "waiting_for_confirmation");
    return cases;
  }, [cases, tab]);

  const selectedCase = useMemo(() => cases.find((c) => c.id === selectedId) ?? null, [cases, selectedId]);
  const liveAge = useLiveAge(selectedCase?.position);

  const loadFree = async (caseId: string) => {
    try {
      const res = await transferApi.freeAmbulances(token, caseId);
      setFree(res.ambulances);
    } catch (e) {
      setError((e as TransferApiError).message);
    }
  };

  useEffect(() => {
    if (tab === "fleet") {
      transferApi.fleet(token).then((r) => setFleet(r.ambulances)).catch((e) => setError((e as TransferApiError).message));
    } else if (tab === "times") {
      transferApi.times(token).then(setAverages).catch((e) => setError((e as TransferApiError).message));
    }
  }, [tab, token]);

  useEffect(() => {
    if (!selectedCase) { setFree([]); setTimeline(null); setAudit(null); return; }
    setBasicAmb(null); setBasicReason(""); setReplaceMode(false); setReplaceReason("");
    if (selectedCase.next_action === "assign_ambulance" || !selectedCase.ambulance) {
      void loadFree(selectedCase.id);
    }
    transferApi.timeline(token, selectedCase.id).then(setTimeline).catch(() => setTimeline(null));
    transferApi.audit(token, selectedCase.id).then((r) => setAudit(r.entries)).catch(() => setAudit(null));
  }, [token, selectedCase?.id, selectedCase?.updated_at, selectedCase?.next_action]);

  async function doAssign(amb: FreeAmbulance, confirmedBasicReason?: string) {
    if (!selectedCase) return;
    if (!amb.right_type && !confirmedBasicReason) {
      setBasicAmb(amb);
      return;
    }
    if (selectedCase.ambulance && replaceMode && !replaceReason.trim()) {
      setError("Enter a short reason to replace the assigned ambulance.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const updated = await transferApi.assign(token, selectedCase.id, {
        ambulance_id: amb.id,
        reason: selectedCase.ambulance ? replaceReason.trim() : null,
        basic_reason: confirmedBasicReason ?? null,
      });
      onCaseUpdated(updated);
      setBasicAmb(null); setBasicReason(""); setReplaceMode(false); setReplaceReason("");
      setNotice(`Assigned ${amb.id} to ${updated.patient_code || updated.id}.`);
      await onRefreshCases();
    } catch (e) {
      const err = e as TransferApiError;
      if (err.status === 409) {
        setError("Another dispatcher changed this assignment. Reloaded free ambulances.");
        await loadFree(selectedCase.id);
      } else {
        setError(err.message);
      }
    } finally {
      setBusy(false);
    }
  }

  async function doHelpSeen() {
    if (!selectedCase) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.helpSeen(token, selectedCase.id);
      onCaseUpdated(updated);
      setNotice("Marked help call as seen.");
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function doFreeAmbulance() {
    if (!selectedCase || !freeReason.trim()) {
      setError("Call the crew first and enter a short reason to free the ambulance.");
      return;
    }
    setBusy(true); setError("");
    try {
      const updated = await transferApi.freeAmbulance(token, selectedCase.id, { reason: freeReason.trim() });
      onCaseUpdated(updated);
      setFreeReason("");
      setNotice("Ambulance freed and case closed.");
      await onRefreshCases();
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleSim(action: "start" | "stop") {
    if (!selectedCase) return;
    setError("");
    try {
      const res = await transferApi.demoDrive(token, selectedCase.id, {
        action,
        speed: simSpeed,
        auto_steps: simAutoSteps,
      });
      setSimRunning(res.running);
      setNotice(res.running ? `SIMULATED ambulance driving started (${res.speed}x speed).` : "SIMULATED driving stopped.");
    } catch (e) {
      setError((e as TransferApiError).message);
    }
  }

  const casePins: MapPin[] = useMemo(() => {
    if (!selectedCase) return [];
    const list: MapPin[] = [];
    if (selectedCase.sending_hospital) {
      list.push({ id: "send", lat: selectedCase.sending_hospital.lat, lon: selectedCase.sending_hospital.lon, kind: "sending", label: selectedCase.sending_hospital.name, text: "Pickup" });
    }
    if (selectedCase.receiving_hospital) {
      list.push({ id: "recv", lat: selectedCase.receiving_hospital.lat, lon: selectedCase.receiving_hospital.lon, kind: "receiving", label: selectedCase.receiving_hospital.name, text: "Dest" });
    }
    if (selectedCase.position) {
      list.push({
        id: "amb",
        lat: selectedCase.position.lat,
        lon: selectedCase.position.lon,
        kind: "ambulance",
        stale: selectedCase.position.stale,
        label: selectedCase.ambulance?.id ?? "AMB",
        text: `${selectedCase.ambulance?.id ?? "AMB"}${selectedCase.position.stale && liveAge !== null ? ` (${fmtAge(liveAge)})` : ""}`,
      });
    }
    return list;
  }, [selectedCase, liveAge]);

  const fleetPins: MapPin[] = useMemo(
    () => fleet.map((a) => ({
      id: a.id, lat: a.lat, lon: a.lon,
      kind: a.free ? "fleet" : "fleet-busy",
      label: `${a.id} (${a.free ? "free" : "busy"})`,
      text: a.id,
    })),
    [fleet],
  );

  return (
    <div>
      <div className="t-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "open"} onClick={() => setTab("open")}>
          Open ({cases.filter((c) => c.status === "open").length})
        </button>
        <button role="tab" aria-selected={tab === "waiting"} onClick={() => setTab("waiting")}>
          Waiting confirmation ({cases.filter((c) => c.status === "waiting_for_confirmation").length})
        </button>
        <button role="tab" aria-selected={tab === "all"} onClick={() => setTab("all")}>All ({cases.length})</button>
        <button role="tab" aria-selected={tab === "fleet"} onClick={() => setTab("fleet")}>Fleet</button>
        <button role="tab" aria-selected={tab === "times"} onClick={() => setTab("times")}>Average times</button>
      </div>

      {error && <div className="t-banner bad" role="alert">{error}</div>}
      {notice && <div className="t-banner ok" role="status">{notice}</div>}

      {tab === "fleet" && (
        <div className="t-split">
          <div className="t-case-list">
            {fleet.map((a) => (
              <div key={a.id} className="t-hosp-card">
                <div className="t-row-between">
                  <strong>{a.id} · {a.type.toUpperCase()}</strong>
                  <span className={`t-chip ${a.free ? "t-st-ok" : "t-st-warn"}`}>{a.free ? "✓ Free" : "Busy"}</span>
                </div>
                <div className="t-fine">{a.driver_name}</div>
                <div className="t-fine">Equipment: {a.equipment.join(", ")}</div>
                {a.case_id && <div className="t-fine">Case: {a.case_id}</div>}
              </div>
            ))}
          </div>
          <TransferMap roads={roads} pins={fleetPins} night={night} height={420} label="Fleet positions map" />
        </div>
      )}

      {tab === "times" && <AveragesView data={averages} />}

      {(tab === "open" || tab === "waiting" || tab === "all") && (
        <div className="t-split">
          <div className="t-case-list">
            {filtered.length === 0 && <div className="t-panel"><p className="t-muted">No cases in this list.</p></div>}
            {filtered.map((c) => (
              <button
                key={c.id}
                className="t-case-item"
                aria-current={c.id === selectedId}
                onClick={() => onSelectCase(c.id)}
              >
                <div className="t-row-between">
                  <span className="t-code">{c.patient_code || c.id}</span>
                  <span className="t-fine">{fmtTime(c.created_at)}</span>
                </div>
                <div>{c.sending_hospital?.name} → {c.receiving_hospital?.name}</div>
                <div className="t-row-wrap" style={{ marginTop: ".25rem" }}>
                  <span className={`t-chip t-prio-${c.priority || "stable"}`}>{c.priority}</span>
                  {c.ambulance && <span className="t-chip t-st-neutral">{c.ambulance.id}</span>}
                  {c.next_action && <span className="t-chip t-st-warn">{fmtStepName(c.next_action)}</span>}
                </div>
              </button>
            ))}
          </div>

          <div>
            {!selectedCase ? (
              <div className="t-panel"><p className="t-muted">Select a case to dispatch or monitor.</p></div>
            ) : (
              <>
                <div className="t-panel">
                  <NextActionBanner action={selectedCase.next_action} role="dispatcher" />
                  <CaseHeader c={selectedCase} options={options} lang={lang} />

                  {selectedCase.help && !selectedCase.help.seen_at && (
                    <div className="t-banner bad">
                      <strong>Driver needs help ({selectedCase.help.kind}) at {fmtTime(selectedCase.help.at)}!</strong>
                      <div style={{ marginTop: ".4rem" }}>
                        <button type="button" className="danger" disabled={busy} onClick={doHelpSeen}>I have seen it</button>
                      </div>
                    </div>
                  )}

                  {selectedCase.next_action === "free_ambulance" && (
                    <div className="t-panel" style={{ background: "var(--t-warn-bg)", borderColor: "var(--t-warn)" }}>
                      <h3>Free the ambulance</h3>
                      <p><strong>Call the crew first. They may still be busy.</strong></p>
                      <label className="t-field">
                        <span>Reason</span>
                        <input value={freeReason} onChange={(e) => setFreeReason(e.target.value)} placeholder="e.g. Crew called, handover finished" />
                        <PrivacyNote options={options} form="free_ambulance" field="reason" lang={lang} />
                      </label>
                      <button type="button" className="warn-btn" disabled={busy} onClick={doFreeAmbulance}>Free the ambulance</button>
                    </div>
                  )}

                  <div className="t-grid-2">
                    <div>
                      <h4>Assigned ambulance</h4>
                      {selectedCase.ambulance ? (
                        <p>
                          <strong>{selectedCase.ambulance.id}</strong> ({selectedCase.ambulance.type}) — {selectedCase.ambulance.driver_name}<br />
                          Step: {selectedCase.driver_step ? optionLabel(options?.driver_steps, selectedCase.driver_step, lang) : "Waiting for accept"}
                        </p>
                      ) : <p className="t-muted">None assigned yet.</p>}
                      <PositionLine position={selectedCase.position} />
                      {selectedCase.equipment_check && selectedCase.equipment_check.missing.length > 0 && (
                        <div className="t-banner warn" style={{ marginTop: ".4rem" }}>
                          Equipment check missing: <strong>{selectedCase.equipment_check.missing.join(", ")}</strong>
                        </div>
                      )}
                    </div>
                    <div>
                      <h4>Arrival estimate</h4>
                      <EtaCard eta={selectedCase.eta} position={selectedCase.position} />
                    </div>
                  </div>

                  {selectedCase.status === "open" && selectedCase.ambulance && (
                    <div className="t-panel" style={{ marginTop: ".75rem", background: "var(--t-surface-2)" }}>
                      <div className="t-row-between">
                        <h3><SimBadge text="SIMULATED" /> Demo drive controls</h3>
                        <button type="button" className="small" onClick={() => { setReplaceMode(!replaceMode); if (!replaceMode) void loadFree(selectedCase.id); }}>
                          {replaceMode ? "Close replace" : "Replace ambulance"}
                        </button>
                      </div>
                      <div className="t-row-wrap">
                        <label style={{ display: "flex", alignItems: "center", gap: ".4rem" }}>
                          Speed:
                          <select style={{ width: "auto" }} value={simSpeed} onChange={(e) => setSimSpeed(Number(e.target.value))}>
                            <option value={5}>5x</option>
                            <option value={15}>15x</option>
                            <option value={30}>30x</option>
                          </select>
                        </label>
                        <label className="t-check">
                          <input type="checkbox" checked={simAutoSteps} onChange={(e) => setSimAutoSteps(e.target.checked)} />
                          <span>Auto-tap driver steps</span>
                        </label>
                        <button type="button" className="accent small" onClick={() => toggleSim("start")}>
                          {simRunning ? "Restart simulated drive" : "Start simulated drive"}
                        </button>
                        <button type="button" className="small" onClick={() => toggleSim("stop")}>Stop</button>
                      </div>
                    </div>
                  )}

                  {(selectedCase.next_action === "assign_ambulance" || replaceMode) && (
                    <div className="t-panel" style={{ marginTop: ".75rem", background: "var(--t-surface-2)" }}>
                      <h3>{replaceMode ? "Replace ambulance" : "Assign an ambulance"}</h3>
                      {replaceMode && (
                        <label className="t-field">
                          <span>Reason for replacing</span>
                          <input value={replaceReason} onChange={(e) => setReplaceReason(e.target.value)} placeholder="e.g. Breakdown / closer unit" />
                          <PrivacyNote options={options} form="assign" field="reason" lang={lang} />
                        </label>
                      )}
                      {free.length === 0 && <p className="t-muted">No free ambulances loaded.</p>}
                      {free.map((a) => (
                        <div key={a.id} className={`t-hosp-card ${!a.right_type ? "partial" : ""}`}>
                          <div className="t-row-between">
                            <strong>{a.id} · {a.type.toUpperCase()} ({a.driver_name})</strong>
                            <span className={`t-chip ${a.right_type ? "t-st-ok" : "t-st-warn"}`}>
                              {a.right_type ? "✓ Right type" : "▲ Basic for advanced"}
                            </span>
                          </div>
                          <EtaCard eta={a.estimate} compact />
                          {a.missing_equipment.length > 0 && (
                            <p className="t-error">Missing equipment: {a.missing_equipment.join(", ")}</p>
                          )}
                          {a.warnings.map((w, i) => <div key={i} className="t-fine">⚠ {w}</div>)}
                          <button
                            type="button"
                            className={a.right_type ? "primary small" : "warn-btn small"}
                            disabled={busy}
                            onClick={() => doAssign(a)}
                          >
                            {a.right_type ? `Assign ${a.id}` : `Use basic ${a.id}…`}
                          </button>
                        </div>
                      ))}

                      {basicAmb && (
                        <div className="t-banner warn" style={{ marginTop: ".5rem" }}>
                          <strong>Confirm basic ambulance {basicAmb.id} for an advanced case</strong>
                          <p>Missing: {basicAmb.missing_equipment.join(", ") || "none listed"}</p>
                          <label className="t-field">
                            <span>Short reason (required)</span>
                            <input value={basicReason} onChange={(e) => setBasicReason(e.target.value)} placeholder="e.g. Nearest ALS is 25 min away" />
                            <PrivacyNote options={options} form="assign" field="basic_reason" lang={lang} />
                          </label>
                          <div className="t-row-wrap">
                            <button
                              type="button"
                              className="warn-btn"
                              disabled={busy || !basicReason.trim()}
                              onClick={() => doAssign(basicAmb, basicReason.trim())}
                            >
                              Confirm basic ambulance
                            </button>
                            <button type="button" onClick={() => { setBasicAmb(null); setBasicReason(""); }}>Cancel</button>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {casePins.length > 0 && (
                  <TransferMap roads={roads} pins={casePins} night={night} height={280} label="Dispatch live map" />
                )}

                <TimelineView timeline={timeline} />
                <AuditView entries={audit} />
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
