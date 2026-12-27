import { useEffect, useMemo, useState } from "react";
import { transferApi, TransferApiError } from "./api";
import {
  AuditView, AveragesView, CaseHeader, EtaCard, fmtAge, fmtStepName, fmtTime,
  NextActionBanner, optionLabel, PositionLine, PrivacyNote, TimelineView,
  useLiveAge,
} from "./components";
import { TransferMap, type MapPin } from "./TransferMap";
import type {
  AuditRow, AveragesOut, CaseOut, CheckState, Lang, Need, OptionsOut,
  TimelineOut,
} from "./types";

export function ReceiverView({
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
  const [tab, setTab] = useState<"cases" | "times">("cases");
  const [answerMode, setAnswerMode] = useState<"accepted_with_limits" | "declined" | null>(null);
  const [answerReason, setAnswerReason] = useState("");
  const [answerLimits, setAnswerLimits] = useState("");
  const [cannotProvide, setCannotProvide] = useState<Need[]>([]);
  const [checkWho, setCheckWho] = useState("");
  const [gateText, setGateText] = useState("");
  const [notArrivedNote, setNotArrivedNote] = useState("");
  const [showNotArrived, setShowNotArrived] = useState(false);
  const [timeline, setTimeline] = useState<TimelineOut | null>(null);
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [averages, setAverages] = useState<AveragesOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedCase = useMemo(() => cases.find((c) => c.id === selectedId) ?? null, [cases, selectedId]);
  const liveAge = useLiveAge(selectedCase?.position);

  useEffect(() => {
    if (tab === "times") {
      transferApi.times(token).then(setAverages).catch((e) => setError((e as TransferApiError).message));
    }
  }, [tab, token]);

  useEffect(() => {
    if (!selectedCase) { setTimeline(null); setAudit(null); return; }
    setAnswerMode(null); setAnswerReason(""); setAnswerLimits(""); setCannotProvide([]);
    setShowNotArrived(false); setNotArrivedNote("");
    setGateText(selectedCase.readiness?.entry_gate ?? "");
    transferApi.timeline(token, selectedCase.id).then(setTimeline).catch(() => setTimeline(null));
    transferApi.audit(token, selectedCase.id).then((r) => setAudit(r.entries)).catch(() => setAudit(null));
  }, [token, selectedCase?.id, selectedCase?.updated_at]);

  async function doAnswer(answer: "accepted" | "accepted_with_limits" | "declined") {
    if (!selectedCase) return;
    if (answer === "declined" && !answerReason.trim()) {
      setError("Enter a short reason to decline.");
      return;
    }
    if (answer === "accepted_with_limits" && !answerLimits.trim()) {
      setError("Describe the limits (e.g. ICU bed ready in 20 minutes).");
      return;
    }
    setBusy(true); setError("");
    try {
      const updated = await transferApi.answer(token, selectedCase.id, {
        answer,
        reason: answer === "declined" ? answerReason.trim() : null,
        limits: answer === "accepted_with_limits" ? answerLimits.trim() : null,
        cannot_provide: answer === "accepted_with_limits" ? cannotProvide : [],
      });
      onCaseUpdated(updated);
      setAnswerMode(null);
      setNotice(`Answer recorded: ${fmtStepName(answer)}.`);
      await onRefreshCases();
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function updateChecklist(itemId: string, status: CheckState) {
    if (!selectedCase) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.checklist(token, selectedCase.id, itemId, {
        status,
        who: checkWho.trim() || null,
      });
      onCaseUpdated(updated);
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function saveGate(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCase || !gateText.trim()) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.gate(token, selectedCase.id, { gate: gateText.trim() });
      onCaseUpdated(updated);
      setNotice(`Entry gate updated to: ${gateText.trim()}`);
    } catch (err) {
      setError((err as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function doReceived() {
    if (!selectedCase) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.received(token, selectedCase.id);
      onCaseUpdated(updated);
      setNotice("Confirmed: patient received.");
      await onRefreshCases();
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function doNotArrived() {
    if (!selectedCase) return;
    setBusy(true); setError("");
    try {
      const updated = await transferApi.notArrived(token, selectedCase.id, { note: notArrivedNote.trim() || null });
      onCaseUpdated(updated);
      setShowNotArrived(false);
      setNotice("Reported: patient has NOT arrived. Ambulance service and sending hospital notified.");
      await onRefreshCases();
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  const pins: MapPin[] = useMemo(() => {
    if (!selectedCase) return [];
    const list: MapPin[] = [];
    if (selectedCase.sending_hospital) {
      list.push({ id: "send", lat: selectedCase.sending_hospital.lat, lon: selectedCase.sending_hospital.lon, kind: "sending", label: selectedCase.sending_hospital.name, text: "From" });
    }
    if (selectedCase.receiving_hospital) {
      list.push({ id: "recv", lat: selectedCase.receiving_hospital.lat, lon: selectedCase.receiving_hospital.lon, kind: "receiving", label: selectedCase.receiving_hospital.name, text: "You" });
    }
    if (selectedCase.position) {
      list.push({
        id: "amb",
        lat: selectedCase.position.lat,
        lon: selectedCase.position.lon,
        kind: "ambulance",
        stale: selectedCase.position.stale,
        label: selectedCase.ambulance?.id ?? "Ambulance",
        text: `${selectedCase.ambulance?.id ?? "AMB"}${selectedCase.position.stale && liveAge !== null ? ` (${fmtAge(liveAge)})` : ""}`,
      });
    }
    return list;
  }, [selectedCase, liveAge]);

  return (
    <div>
      <div className="t-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "cases"} onClick={() => setTab("cases")}>Incoming & past ({cases.length})</button>
        <button role="tab" aria-selected={tab === "times"} onClick={() => setTab("times")}>Average times</button>
      </div>

      {error && <div className="t-banner bad" role="alert">{error}</div>}
      {notice && <div className="t-banner ok" role="status">{notice}</div>}

      {tab === "times" && <AveragesView data={averages} />}

      {tab === "cases" && (
        <div className="t-split">
          <div className="t-case-list">
            {cases.length === 0 && <div className="t-panel"><p className="t-muted">No incoming referrals yet.</p></div>}
            {cases.map((c) => (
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
                <div>From: {c.sending_hospital?.name}</div>
                <div className="t-row-wrap" style={{ marginTop: ".25rem" }}>
                  <span className={`t-chip t-prio-${c.priority || "stable"}`}>{c.priority}</span>
                  {c.next_action && <span className="t-chip t-st-warn">{fmtStepName(c.next_action)}</span>}
                </div>
              </button>
            ))}
          </div>

          <div>
            {!selectedCase ? (
              <div className="t-panel"><p className="t-muted">Select an incoming referral to respond or prepare.</p></div>
            ) : (
              <>
                <div className="t-panel">
                  <NextActionBanner action={selectedCase.next_action} role="receiver" />
                  <CaseHeader c={selectedCase} options={options} lang={lang} />

                  {selectedCase.referral && (
                    <div className="t-panel" style={{ background: "var(--t-surface-2)" }}>
                      <h3>Referral details</h3>
                      <p><strong>Reason:</strong> {selectedCase.referral.reason}</p>
                      <p>
                        <strong>Age group:</strong> {optionLabel(options?.age_groups, selectedCase.referral.age_group, lang)} ·{" "}
                        <strong>Ambulance requested:</strong> {selectedCase.referral.ambulance_type} ·{" "}
                        <strong>Contact:</strong> {selectedCase.referral.contact_person}
                      </p>
                      {selectedCase.referral.note && <p><strong>Note:</strong> {selectedCase.referral.note}</p>}
                    </div>
                  )}

                  {selectedCase.basic_for_advanced && (
                    <div className="t-banner warn">
                      <strong>Basic ambulance arriving for an advanced case.</strong><br />
                      Missing equipment on ambulance: <strong>{selectedCase.basic_for_advanced.missing_equipment.join(", ") || "none listed"}</strong>.
                      Reason: {selectedCase.basic_for_advanced.reason}
                    </div>
                  )}

                  {selectedCase.next_action === "answer_referral" && (
                    <div className="t-panel" style={{ background: "var(--t-surface-2)" }}>
                      <h3>Respond to referral</h3>
                      <div className="t-row-wrap">
                        <button type="button" className="primary" disabled={busy} onClick={() => void doAnswer("accepted")}>Accept</button>
                        <button type="button" className="warn-btn" disabled={busy} onClick={() => setAnswerMode("accepted_with_limits")}>Accept with limits</button>
                        <button type="button" className="danger-outline" disabled={busy} onClick={() => setAnswerMode("declined")}>Decline</button>
                      </div>

                      {answerMode === "accepted_with_limits" && (
                        <div style={{ marginTop: ".75rem" }}>
                          <label className="t-field">
                            <span>What are the limits?</span>
                            <input value={answerLimits} onChange={(e) => setAnswerLimits(e.target.value)} placeholder="e.g. ICU bed ready in 20 min" />
                            <PrivacyNote options={options} form="answer" field="limits" lang={lang} />
                          </label>
                          <div className="t-row-wrap" style={{ marginBottom: ".5rem" }}>
                            <span className="t-fine">Cannot provide:</span>
                            {(selectedCase.needs ?? []).map((n) => (
                              <label key={n} className="t-check">
                                <input
                                  type="checkbox"
                                  checked={cannotProvide.includes(n)}
                                  onChange={(e) => setCannotProvide((prev) => e.target.checked ? [...prev, n] : prev.filter((x) => x !== n))}
                                />
                                <span>{optionLabel(options?.needs, n, lang)}</span>
                              </label>
                            ))}
                          </div>
                          <button type="button" className="warn-btn" disabled={busy} onClick={() => void doAnswer("accepted_with_limits")}>
                            Confirm accept with limits
                          </button>
                        </div>
                      )}

                      {answerMode === "declined" && (
                        <div style={{ marginTop: ".75rem" }}>
                          <label className="t-field">
                            <span>Reason for declining</span>
                            <input value={answerReason} onChange={(e) => setAnswerReason(e.target.value)} placeholder="e.g. No ICU bed or cath lab down" />
                            <PrivacyNote options={options} form="answer" field="reason" lang={lang} />
                          </label>
                          <button type="button" className="danger" disabled={busy} onClick={() => void doAnswer("declined")}>Confirm decline</button>
                        </div>
                      )}
                    </div>
                  )}

                  {(selectedCase.next_action === "confirm_received" || selectedCase.status === "closed_unconfirmed") && (
                    <div className="t-panel" style={{ background: selectedCase.next_action === "confirm_received" ? "var(--t-warn-bg)" : "var(--t-surface-2)" }}>
                      <h3>{selectedCase.status === "closed_unconfirmed" ? "Late handover record" : "Confirm patient handover"}</h3>
                      <div className="t-row-wrap">
                        <button type="button" className={selectedCase.status === "closed_unconfirmed" ? "small primary" : "primary"} disabled={busy} onClick={() => void doReceived()}>
                          Patient received
                        </button>
                        <button type="button" className={selectedCase.status === "closed_unconfirmed" ? "small danger-outline" : "danger-outline"} disabled={busy} onClick={() => setShowNotArrived(!showNotArrived)}>
                          Patient has not arrived
                        </button>
                      </div>
                      {showNotArrived && (
                        <div style={{ marginTop: ".6rem" }}>
                          <label className="t-field">
                            <span>Optional note</span>
                            <input value={notArrivedNote} onChange={(e) => setNotArrivedNote(e.target.value)} placeholder="What happened at the gate?" />
                            <PrivacyNote options={options} form="not_arrived" field="note" lang={lang} />
                          </label>
                          <button type="button" className="danger" disabled={busy} onClick={() => void doNotArrived()}>
                            Confirm patient has NOT arrived
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {selectedCase.confirmation?.hospital_at && (
                    <div className="t-banner ok">
                      Hospital confirmed received at {fmtTime(selectedCase.confirmation.hospital_at)} ·
                      Driver "Handover done": <strong>{selectedCase.confirmation.driver_at ? fmtTime(selectedCase.confirmation.driver_at) : "not tapped"}</strong>
                    </div>
                  )}

                  <div className="t-grid-2" style={{ marginTop: ".6rem" }}>
                    <div>
                      <h4>Inbound ambulance</h4>
                      <p>
                        {selectedCase.ambulance ? `${selectedCase.ambulance.id} (${selectedCase.ambulance.type})` : "Not assigned yet"}
                        {selectedCase.driver_step ? ` · ${optionLabel(options?.driver_steps, selectedCase.driver_step, lang)}` : ""}
                      </p>
                      <PositionLine position={selectedCase.position} />
                    </div>
                    <div>
                      <h4>Arrival estimate</h4>
                      <EtaCard eta={selectedCase.eta} position={selectedCase.position} />
                    </div>
                  </div>
                </div>

                {selectedCase.checklist && selectedCase.checklist.length > 0 && selectedCase.hospital_answer?.state !== "declined" && (
                  <div className="t-panel">
                    <h3>Readiness checklist</h3>
                    <label className="t-field">
                      <span>Who is arranging (team/desk, optional)</span>
                      <input value={checkWho} onChange={(e) => setCheckWho(e.target.value)} placeholder="e.g. ICU nurse in charge" />
                      <PrivacyNote options={options} form="checklist" field="who" lang={lang} />
                    </label>
                    {selectedCase.checklist.map((item) => (
                      <div key={item.id} className="t-check-row">
                        <div>
                          <strong>{item.label[lang] || item.label.en}</strong>
                          <div className="t-fine">
                            Status: {optionLabel(options?.checklist_states, item.status, lang)}
                            {item.who ? ` · ${item.who}` : ""}
                          </div>
                        </div>
                        <div className="t-row-wrap">
                          <button type="button" className="small" disabled={busy || item.status === "arranging"} onClick={() => void updateChecklist(item.id, "arranging")}>
                            Arranging
                          </button>
                          <button type="button" className="small primary" disabled={busy || item.status === "ready"} onClick={() => void updateChecklist(item.id, "ready")}>
                            Ready
                          </button>
                        </div>
                      </div>
                    ))}
                    <form onSubmit={saveGate} style={{ marginTop: ".85rem" }}>
                      <label className="t-field">
                        <span>Entry gate for ambulance</span>
                        <div className="t-row-wrap">
                          <input style={{ flex: 1 }} value={gateText} onChange={(e) => setGateText(e.target.value)} placeholder="e.g. Gate 2, Emergency bay" />
                          <button type="submit" className="accent" disabled={busy}>Save gate</button>
                        </div>
                        <PrivacyNote options={options} form="gate" field="gate" lang={lang} />
                      </label>
                    </form>
                  </div>
                )}

                {pins.length > 0 && <TransferMap roads={roads} pins={pins} night={night} height={280} label="Incoming ambulance map" />}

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
