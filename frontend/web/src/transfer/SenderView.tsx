import { useEffect, useMemo, useRef, useState } from "react";
import { transferApi, TransferApiError } from "./api";
import {
  AuditView, AveragesView, CaseHeader, EtaCard, fmtAge, fmtStepName, fmtTime,
  NextActionBanner, optionLabel, PositionLine, PrivacyNote, SimBadge,
  TimelineView, useLiveAge,
} from "./components";
import { TransferMap, type MapPin } from "./TransferMap";
import type {
  AgeGroup, AiField, AiFieldName, AiStatus, AmbulanceType, AuditRow,
  AveragesOut, CaseOut, Lang, Need, OptionsOut, Priority, SampleReferral,
  ShortlistHospital, TimelineOut,
} from "./types";

const WHY_TEXT: Record<NonNullable<AiField["why"]>, string> = {
  medical: "Medical need: always check",
  not_found: "The AI found nothing. Read the note",
  not_in_note: "The AI's words are not in the note, so it was left empty",
  unclear: "The note is not clear here",
  orders_in_note: "Check everything: this note has unusual sentences",
};

function makeRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function AiBadge({ field }: { field?: AiField }) {
  if (!field) return null;
  if (field.check === "sure") {
    return <span className="t-ai-tag sure">Filled by AI · Found in the note</span>;
  }
  const reason = field.why ? WHY_TEXT[field.why] : "Check carefully";
  return <span className="t-ai-tag check">Filled by AI · Please check — {reason}</span>;
}

export function SenderView({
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
  const [tab, setTab] = useState<"cases" | "new" | "times">("new");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // New referral form
  const [priority, setPriority] = useState<Priority | "">("");
  const [reason, setReason] = useState("");
  const [needs, setNeeds] = useState<Need[]>([]);
  const [otherNeed, setOtherNeed] = useState("");
  const [ageGroup, setAgeGroup] = useState<AgeGroup>("unknown");
  const [ambulanceType, setAmbulanceType] = useState<AmbulanceType>("advanced");
  const [contactPerson, setContactPerson] = useState("");
  const [note, setNote] = useState("");
  const [receivingHospital, setReceivingHospital] = useState("");
  const [staffConfirmed, setStaffConfirmed] = useState(false);
  const [requestId, setRequestId] = useState<string>(() => makeRequestId());
  const [sending, setSending] = useState(false);

  // Undo chip removal
  const [undoNeed, setUndoNeed] = useState<{ need: Need; other?: string } | null>(null);
  const undoTimerRef = useRef<number | null>(null);

  // Shortlist
  const [shortlist, setShortlist] = useState<ShortlistHospital[]>([]);
  const [shortlistHow, setShortlistHow] = useState("");
  const [shortlistBusy, setShortlistBusy] = useState(false);

  // AI note reading (non-blocking polling, never overwrites touched fields)
  const [aiNote, setAiNote] = useState("");
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null);
  const [aiReading, setAiReading] = useState(false);
  const [aiSeconds, setAiSeconds] = useState(0);
  const [aiMessage, setAiMessage] = useState("");
  const [aiMeta, setAiMeta] = useState<Partial<Record<AiFieldName, AiField>>>({});
  const [aiNotFilled, setAiNotFilled] = useState<Partial<Record<AiFieldName, AiField>>>({});
  const [aiFilledNames, setAiFilledNames] = useState<Set<AiFieldName>>(new Set());
  const touchedRef = useRef<Set<AiFieldName>>(new Set());
  const pollTimerRef = useRef<number | null>(null);
  const activeReadingIdRef = useRef<string | null>(null);

  // Selected case extras
  const selectedCase = useMemo(() => cases.find((c) => c.id === selectedId) ?? null, [cases, selectedId]);
  const [timeline, setTimeline] = useState<TimelineOut | null>(null);
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [averages, setAverages] = useState<AveragesOut | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [showCancel, setShowCancel] = useState(false);
  const [showChangeHosp, setShowChangeHosp] = useState(false);
  const [changeReason, setChangeReason] = useState("");
  const [changeShortlist, setChangeShortlist] = useState<ShortlistHospital[]>([]);
  const [actionBusy, setActionBusy] = useState(false);
  const liveAge = useLiveAge(selectedCase?.position);

  const touch = (field: AiFieldName) => {
    touchedRef.current.add(field);
  };

  useEffect(() => {
    transferApi.aiStatus(token).then(setAiStatus).catch(() => setAiStatus(null));
    return () => {
      if (pollTimerRef.current !== null) window.clearTimeout(pollTimerRef.current);
      if (undoTimerRef.current !== null) window.clearTimeout(undoTimerRef.current);
    };
  }, [token]);

  useEffect(() => {
    if (tab !== "new") return;
    let alive = true;
    setShortlistBusy(true);
    transferApi.shortlist(token, { needs })
      .then((res) => {
        if (!alive) return;
        setShortlist(res.hospitals);
        setShortlistHow(res.how);
      })
      .catch(() => { /* keep previous list */ })
      .finally(() => { if (alive) setShortlistBusy(false); });
    return () => { alive = false; };
  }, [token, tab, needs.join(",")]);

  useEffect(() => {
    if (tab === "times") {
      transferApi.times(token).then(setAverages).catch((e) => setError((e as TransferApiError).message));
    }
  }, [tab, token]);

  useEffect(() => {
    if (!selectedCase) { setTimeline(null); setAudit(null); return; }
    setShowCancel(false);
    setShowChangeHosp(false);
    transferApi.timeline(token, selectedCase.id).then(setTimeline).catch(() => setTimeline(null));
    transferApi.audit(token, selectedCase.id).then((r) => setAudit(r.entries)).catch(() => setAudit(null));
  }, [token, selectedCase?.id, selectedCase?.updated_at]);

  function applySample(s: SampleReferral) {
    setPriority(s.priority);
    setReason(s.reason); touch("reason");
    setNeeds([...s.needs]); touch("needs");
    setOtherNeed(s.other_need ?? "");
    setAgeGroup(s.age_group); touch("age_group");
    setAmbulanceType(s.ambulance_type); touch("ambulance_type");
    setNote(s.note ?? "");
    setContactPerson("Duty doctor, casualty desk"); touch("contact_person");
    setStaffConfirmed(false);
    setNotice("Sample referral loaded. Choose a hospital, check every field, and confirm before sending.");
  }

  function addNeed(n: Need) {
    touch("needs");
    setNeeds((prev) => (prev.includes(n) ? prev : [...prev, n]));
  }

  function removeNeed(n: Need) {
    touch("needs");
    const prevOther = n === "other" ? otherNeed : undefined;
    setNeeds((prev) => prev.filter((x) => x !== n));
    if (n === "other") {
      setOtherNeed("");
      touch("other_need");
    }
    setUndoNeed({ need: n, other: prevOther });
    if (undoTimerRef.current !== null) window.clearTimeout(undoTimerRef.current);
    undoTimerRef.current = window.setTimeout(() => setUndoNeed(null), 6000);
  }

  function applyAiResult(fields: Record<string, AiField> | null, notFilled: Record<string, AiField>) {
    const newMeta: Partial<Record<AiFieldName, AiField>> = {};
    const newFilled = new Set(aiFilledNames);
    for (const [k, f] of Object.entries(fields ?? {})) {
      const name = k as AiFieldName;
      newMeta[name] = f;
      if (touchedRef.current.has(name)) continue;
      if (!f.known) continue;
      newFilled.add(name);
      if (name === "reason" && typeof f.value === "string") setReason(f.value);
      else if (name === "needs" && Array.isArray(f.value)) setNeeds(f.value);
      else if (name === "other_need" && typeof f.value === "string") setOtherNeed(f.value);
      else if (name === "age_group" && typeof f.value === "string") setAgeGroup(f.value as AgeGroup);
      else if (name === "ambulance_type" && typeof f.value === "string") setAmbulanceType(f.value as AmbulanceType);
      else if (name === "contact_person" && typeof f.value === "string") setContactPerson(f.value);
      else if (name === "note" && typeof f.value === "string") setNote(f.value);
    }
    setAiMeta((prev) => ({ ...prev, ...newMeta }));
    setAiNotFilled(notFilled as Partial<Record<AiFieldName, AiField>>);
    setAiFilledNames(newFilled);
  }

  function applyNotFilledSuggestion(name: AiFieldName, f: AiField) {
    if (name === "needs" && Array.isArray(f.value)) {
      setNeeds((prev) => Array.from(new Set([...prev, ...f.value as Need[]])));
    } else if (name === "reason" && typeof f.value === "string") setReason(f.value);
    else if (name === "other_need" && typeof f.value === "string") setOtherNeed(f.value);
    else if (name === "age_group" && typeof f.value === "string") setAgeGroup(f.value as AgeGroup);
    else if (name === "ambulance_type" && typeof f.value === "string") setAmbulanceType(f.value as AmbulanceType);
    else if (name === "contact_person" && typeof f.value === "string") setContactPerson(f.value);
    else if (name === "note" && typeof f.value === "string") setNote(f.value);
    setAiFilledNames((prev) => new Set(prev).add(name));
    setAiNotFilled((prev) => {
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }

  async function startAiRead() {
    if (!aiNote.trim()) { setError("Paste or type a short note first."); return; }
    setError("");
    setAiMessage("Starting AI reading…");
    setAiReading(true);
    setAiSeconds(0);
    setAiNotFilled({});
    if (pollTimerRef.current !== null) window.clearTimeout(pollTimerRef.current);
    const startedAt = Date.now();
    try {
      const initial = await transferApi.startNoteReading(token, {
        text: aiNote.trim(),
        typed: Array.from(touchedRef.current),
      });
      if (initial.ai === "off" || !initial.id) {
        setAiReading(false);
        setAiMessage(initial.message || "AI could not read this note. Fill in the form by hand.");
        return;
      }
      if (initial.ai === "ready") {
        setAiReading(false);
        setAiMessage(initial.message);
        applyAiResult(initial.fields, initial.not_filled);
        return;
      }
      const rid = initial.id;
      activeReadingIdRef.current = rid;
      setAiMessage(initial.message);
      const poll = async () => {
        if (activeReadingIdRef.current !== rid) return;
        const elapsed = (Date.now() - startedAt) / 1000;
        if (elapsed > 45) {
          setAiReading(false);
          setAiMessage("AI could not read this note within 45 seconds. Fill in the form by hand.");
          return;
        }
        try {
          const r = await transferApi.pollNoteReading(token, rid, Array.from(touchedRef.current));
          setAiSeconds(r.seconds);
          setAiMessage(r.message);
          if (r.ai === "ready") {
            setAiReading(false);
            applyAiResult(r.fields, r.not_filled);
            return;
          }
          if (r.ai === "off") {
            setAiReading(false);
            return;
          }
          pollTimerRef.current = window.setTimeout(poll, 1000);
        } catch {
          setAiReading(false);
          setAiMessage("AI could not read this note. Fill in the form by hand.");
        }
      };
      pollTimerRef.current = window.setTimeout(poll, 1000);
    } catch (e) {
      setAiReading(false);
      setAiMessage((e as TransferApiError).message || "AI could not read this note.");
    }
  }

  async function submitReferral(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    if (!priority) { setError("Choose a priority."); return; }
    if (!reason.trim()) { setError("Enter the reason for transfer."); return; }
    if (!contactPerson.trim()) { setError("Enter the contact person or desk."); return; }
    if (!receivingHospital) { setError("Choose a receiving hospital from the shortlist."); return; }
    if (!staffConfirmed) { setError("Confirm that you have checked every field."); return; }
    setSending(true);
    try {
      const created = await transferApi.createCase(token, {
        priority,
        reason: reason.trim(),
        needs,
        other_need: needs.includes("other") && otherNeed.trim() ? otherNeed.trim() : null,
        age_group: ageGroup,
        ambulance_type: ambulanceType,
        receiving_hospital: receivingHospital,
        contact_person: contactPerson.trim(),
        note: note.trim() || null,
        ai_filled: Array.from(aiFilledNames),
        staff_confirmed: true,
        request_id: requestId,
      });
      onCaseUpdated(created);
      onSelectCase(created.id);
      setTab("cases");
      setNotice(`Referral sent: ${created.patient_code || created.id}`);
      // Reset form
      setPriority(""); setReason(""); setNeeds([]); setOtherNeed(""); setAgeGroup("unknown");
      setAmbulanceType("advanced"); setContactPerson(""); setNote(""); setReceivingHospital("");
      setStaffConfirmed(false); setAiNote(""); setAiMeta({}); setAiNotFilled({});
      setAiFilledNames(new Set()); touchedRef.current = new Set(); setRequestId(makeRequestId());
      await onRefreshCases();
    } catch (err) {
      setError((err as TransferApiError).message);
    } finally {
      setSending(false);
    }
  }

  async function openChangeHospital() {
    if (!selectedCase) return;
    setShowChangeHosp(true);
    setError("");
    try {
      const res = await transferApi.shortlist(token, { needs: selectedCase.needs ?? [], case_id: selectedCase.id });
      setChangeShortlist(res.hospitals);
    } catch (err) {
      setError((err as TransferApiError).message);
    }
  }

  async function doChangeHospital(hospitalId: string) {
    if (!selectedCase) return;
    const isNoAnswer = selectedCase.hospital_answer?.state === "waiting" && (selectedCase.hospital_answer.reminders ?? 0) > 0;
    if (isNoAnswer && !changeReason.trim()) {
      setError("Enter a short reason when switching away from a hospital that has not answered.");
      return;
    }
    setActionBusy(true);
    setError("");
    try {
      const updated = await transferApi.changeHospital(token, selectedCase.id, {
        receiving_hospital: hospitalId,
        reason: changeReason.trim() || null,
      });
      onCaseUpdated(updated);
      setShowChangeHosp(false);
      setChangeReason("");
      setNotice(`Switched hospital to ${updated.receiving_hospital?.name}.`);
    } catch (err) {
      setError((err as TransferApiError).message);
    } finally {
      setActionBusy(false);
    }
  }

  async function doCancel() {
    if (!selectedCase || !cancelReason.trim()) { setError("Enter a reason to cancel."); return; }
    setActionBusy(true);
    setError("");
    try {
      const updated = await transferApi.cancelCase(token, selectedCase.id, { reason: cancelReason.trim() });
      onCaseUpdated(updated);
      setShowCancel(false);
      setCancelReason("");
      setNotice("Case cancelled.");
    } catch (err) {
      setError((err as TransferApiError).message);
    } finally {
      setActionBusy(false);
    }
  }

  const mapPins: MapPin[] = useMemo(() => {
    if (!selectedCase) return [];
    const list: MapPin[] = [];
    if (selectedCase.sending_hospital) {
      list.push({ id: "send", lat: selectedCase.sending_hospital.lat, lon: selectedCase.sending_hospital.lon, kind: "sending", label: selectedCase.sending_hospital.name, text: "Start" });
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
        label: selectedCase.ambulance?.id ?? "Ambulance",
        text: `${selectedCase.ambulance?.id ?? "AMB"}${selectedCase.position.stale && liveAge !== null ? ` (${fmtAge(liveAge)})` : ""}`,
      });
    }
    return list;
  }, [selectedCase, liveAge]);

  return (
    <div>
      <div className="t-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "new"} onClick={() => setTab("new")}>New referral</button>
        <button role="tab" aria-selected={tab === "cases"} onClick={() => setTab("cases")}>Cases ({cases.length})</button>
        <button role="tab" aria-selected={tab === "times"} onClick={() => setTab("times")}>Average times</button>
      </div>

      {error && <div className="t-banner bad" role="alert">{error}</div>}
      {notice && <div className="t-banner ok" role="status">{notice}</div>}

      {tab === "new" && (
        <div className="t-form-split">
          <form className="t-panel" onSubmit={submitReferral}>
            <div className="t-row-between">
              <h2>New patient referral</h2>
              {options?.sample_referrals && options.sample_referrals.length > 0 && (
                <div className="t-row-wrap">
                  {options.sample_referrals.map((s, i) => (
                    <button key={i} type="button" className="small" onClick={() => applySample(s)}>
                      Sample {i + 1}: {s.priority}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="t-panel" style={{ background: "var(--t-surface-2)" }}>
              <div className="t-row-between">
                <h3>Optional: Fill from note (AI helper)</h3>
                <span className="t-chip t-st-neutral">
                  AI: {aiStatus?.state === "off" ? "off" : aiStatus?.state ?? "checking…"}
                </span>
              </div>
              <label className="t-field">
                <span>Referral note</span>
                <textarea
                  value={aiNote}
                  onChange={(e) => setAiNote(e.target.value)}
                  placeholder="Paste short clinical handover text (no patient name, phone or address)."
                />
                <PrivacyNote options={options} form="from_note" field="text" lang={lang} />
              </label>
              <div className="t-row-wrap">
                <button type="button" className="accent" onClick={startAiRead} disabled={aiReading}>
                  {aiReading ? `AI is reading the note… ${Math.round(aiSeconds)} s` : "Fill from note"}
                </button>
                {aiMessage && <span className="t-fine">{aiMessage}</span>}
              </div>
              <p className="t-fine">The form stays open while the AI reads. Anything you type is kept and never overwritten.</p>
            </div>

            <label className="t-field">
              <span>Priority (staff must choose)</span>
              <select value={priority} onChange={(e) => setPriority(e.target.value as Priority)} required>
                <option value="">— choose priority —</option>
                {(options?.priorities ?? []).map((o) => (
                  <option key={o.id} value={o.id}>{optionLabel(options?.priorities, o.id, lang)}</option>
                ))}
              </select>
            </label>

            <label className="t-field">
              <span>Reason for transfer <AiBadge field={aiMeta.reason} /></span>
              <input
                value={reason}
                onChange={(e) => { touch("reason"); setReason(e.target.value); }}
                placeholder="e.g. Chest pain, needs angiography"
                required
              />
              <PrivacyNote options={options} form="referral" field="reason" lang={lang} />
              {aiNotFilled.reason?.known && (
                <div className="t-ai-not-filled">
                  <span>The AI also found: <strong>{String(aiNotFilled.reason.value)}</strong></span>
                  <button type="button" className="small" onClick={() => applyNotFilledSuggestion("reason", aiNotFilled.reason!)}>Use</button>
                </div>
              )}
            </label>

            <div className="t-field" style={{ marginBottom: ".75rem" }}>
              <span>What is needed <AiBadge field={aiMeta.needs} /></span>
              {needs.length === 0 ? (
                <p className="t-fine">No needs selected yet (empty list is allowed). Tap below to add.</p>
              ) : (
                <div className="t-need-chips">
                  {needs.map((n) => (
                    <span key={n} className="t-need-chip">
                      {optionLabel(options?.needs, n, lang)}
                      <button type="button" aria-label={`Remove ${n}`} onClick={() => removeNeed(n)}>×</button>
                    </span>
                  ))}
                </div>
              )}
              {undoNeed && (
                <div className="t-row-wrap">
                  <span className="t-fine">Removed {optionLabel(options?.needs, undoNeed.need, lang)}.</span>
                  <button
                    type="button"
                    className="small"
                    onClick={() => {
                      addNeed(undoNeed.need);
                      if (undoNeed.need === "other" && undoNeed.other) setOtherNeed(undoNeed.other);
                      setUndoNeed(null);
                    }}
                  >
                    Undo
                  </button>
                </div>
              )}
              <div className="t-need-add">
                {(options?.needs ?? []).filter((o) => !needs.includes(o.id as Need)).map((o) => (
                  <button key={o.id} type="button" className="small" onClick={() => addNeed(o.id as Need)}>
                    + {optionLabel(options?.needs, o.id, lang)}
                  </button>
                ))}
              </div>
              {aiNotFilled.needs?.known && Array.isArray(aiNotFilled.needs.value) && aiNotFilled.needs.value.length > 0 && (
                <div className="t-ai-not-filled">
                  <span>The AI also found: <strong>{aiNotFilled.needs.value.map((n) => optionLabel(options?.needs, n, lang)).join(", ")}</strong></span>
                  <button type="button" className="small" onClick={() => applyNotFilledSuggestion("needs", aiNotFilled.needs!)}>Add</button>
                </div>
              )}
            </div>

            {needs.includes("other") && (
              <label className="t-field">
                <span>Other need <AiBadge field={aiMeta.other_need} /></span>
                <input
                  value={otherNeed}
                  onChange={(e) => { touch("other_need"); setOtherNeed(e.target.value); }}
                  placeholder="Specify other clinical need"
                />
                <PrivacyNote options={options} form="referral" field="other_need" lang={lang} />
              </label>
            )}

            <div className="t-grid-2">
              <label className="t-field">
                <span>Age group <AiBadge field={aiMeta.age_group} /></span>
                <select value={ageGroup} onChange={(e) => { touch("age_group"); setAgeGroup(e.target.value as AgeGroup); }}>
                  {(options?.age_groups ?? []).map((o) => (
                    <option key={o.id} value={o.id}>{optionLabel(options?.age_groups, o.id, lang)}</option>
                  ))}
                </select>
                {aiNotFilled.age_group?.known && (
                  <div className="t-ai-not-filled">
                    <span>AI found: <strong>{String(aiNotFilled.age_group.value)}</strong></span>
                    <button type="button" className="small" onClick={() => applyNotFilledSuggestion("age_group", aiNotFilled.age_group!)}>Use</button>
                  </div>
                )}
              </label>

              <label className="t-field">
                <span>Ambulance type <AiBadge field={aiMeta.ambulance_type} /></span>
                <select value={ambulanceType} onChange={(e) => { touch("ambulance_type"); setAmbulanceType(e.target.value as AmbulanceType); }}>
                  {(options?.ambulance_types ?? []).map((o) => (
                    <option key={o.id} value={o.id}>{optionLabel(options?.ambulance_types, o.id, lang)}</option>
                  ))}
                </select>
                {aiNotFilled.ambulance_type?.known && (
                  <div className="t-ai-not-filled">
                    <span>AI found: <strong>{String(aiNotFilled.ambulance_type.value)}</strong></span>
                    <button type="button" className="small" onClick={() => applyNotFilledSuggestion("ambulance_type", aiNotFilled.ambulance_type!)}>Use</button>
                  </div>
                )}
              </label>
            </div>

            <label className="t-field">
              <span>Contact person / desk <AiBadge field={aiMeta.contact_person} /></span>
              <input
                value={contactPerson}
                onChange={(e) => { touch("contact_person"); setContactPerson(e.target.value); }}
                placeholder="e.g. Duty doctor, casualty desk"
                required
              />
              <PrivacyNote options={options} form="referral" field="contact_person" lang={lang} />
              {aiNotFilled.contact_person?.known && (
                <div className="t-ai-not-filled">
                  <span>AI found: <strong>{String(aiNotFilled.contact_person.value)}</strong></span>
                  <button type="button" className="small" onClick={() => applyNotFilledSuggestion("contact_person", aiNotFilled.contact_person!)}>Use</button>
                </div>
              )}
            </label>

            <label className="t-field">
              <span>Extra clinical note (optional) <AiBadge field={aiMeta.note} /></span>
              <textarea
                value={note}
                onChange={(e) => { touch("note"); setNote(e.target.value); }}
                placeholder="Short handover detail"
              />
              <PrivacyNote options={options} form="referral" field="note" lang={lang} />
            </label>

            <label className="t-check">
              <input type="checkbox" checked={staffConfirmed} onChange={(e) => setStaffConfirmed(e.target.checked)} />
              <span>I have checked every field (including anything filled by AI) and there is no patient name, phone or address.</span>
            </label>

            <button className="primary" style={{ width: "100%", minHeight: 52 }} disabled={sending}>
              {sending ? "Sending referral…" : "Send referral"}
            </button>
          </form>

          <aside className="t-panel">
            <div className="t-row-between">
              <h3>Choose receiving hospital</h3>
              {shortlistBusy && <span className="t-fine">Updating…</span>}
            </div>
            <p className="t-fine">{shortlistHow || "Simple rules: matching hospitals first, shortest estimated time."}</p>
            {shortlist.map((h) => {
              const selected = receivingHospital === h.id;
              return (
                <div key={h.id} className={`t-hosp-card ${selected ? "selected" : ""} ${!h.matches ? "partial" : ""}`}>
                  <div className="t-row-between">
                    <strong>{h.name}</strong>
                    <SimBadge text="SIMULATED" />
                  </div>
                  <div className="t-row-wrap" style={{ margin: ".3rem 0" }}>
                    <span className={`t-chip ${h.matches ? "t-st-ok" : "t-st-warn"}`}>
                      {h.matches ? "✓ Matches all needs" : `▲ Missing: ${h.missing_text.map((m) => m[lang] || m.en).join(", ")}`}
                    </span>
                  </div>
                  <EtaCard eta={h.estimate} compact />
                  <p className="t-fine">{h.status_note}</p>
                  <button
                    type="button"
                    className={selected ? "primary small" : "small"}
                    style={{ width: "100%" }}
                    onClick={() => setReceivingHospital(h.id)}
                  >
                    {selected ? "✓ Selected" : "Select hospital"}
                  </button>
                </div>
              );
            })}
          </aside>
        </div>
      )}

      {tab === "cases" && (
        <div className="t-split">
          <div className="t-case-list">
            {cases.length === 0 && <div className="t-panel"><p className="t-muted">No referrals yet. Create one in "New referral".</p></div>}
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
                <div>{c.receiving_hospital?.name}</div>
                <div className="t-row-wrap" style={{ marginTop: ".25rem" }}>
                  <span className="t-chip t-st-neutral">{fmtStepName(c.status)}</span>
                  {c.next_action && <span className="t-chip t-st-warn">Action: {fmtStepName(c.next_action)}</span>}
                </div>
              </button>
            ))}
          </div>

          <div>
            {!selectedCase ? (
              <div className="t-panel"><p className="t-muted">Select a referral to view its status.</p></div>
            ) : (
              <>
                <div className="t-panel">
                  <NextActionBanner action={selectedCase.next_action} role="sender" />
                  <CaseHeader c={selectedCase} options={options} lang={lang} />

                  {selectedCase.hospital_answer?.state === "waiting" && (selectedCase.hospital_answer.reminders ?? 0) > 0 && (
                    <div className="t-banner warn" role="alert">
                      <strong>{selectedCase.receiving_hospital?.name} has not answered yet ({selectedCase.hospital_answer.reminders} reminder(s)).</strong>
                      <div className="t-row-wrap" style={{ marginTop: ".5rem" }}>
                        <button type="button" onClick={() => setNotice("Waiting for hospital answer.")}>Wait</button>
                        <button type="button" className="warn-btn" onClick={openChangeHospital}>Choose another hospital</button>
                      </div>
                    </div>
                  )}

                  {selectedCase.status === "waiting_for_confirmation" && (
                    <div className="t-banner info">Waiting for the receiving hospital to confirm the patient arrived.</div>
                  )}

                  {selectedCase.next_action === "choose_another_hospital" && (
                    <button type="button" className="warn-btn" style={{ marginBottom: ".6rem" }} onClick={openChangeHospital}>
                      Choose another hospital
                    </button>
                  )}

                  {selectedCase.basic_for_advanced && (
                    <div className="t-banner warn">
                      <strong>Basic ambulance assigned for an advanced case.</strong>{" "}
                      Reason: {selectedCase.basic_for_advanced.reason}. Missing:{" "}
                      {selectedCase.basic_for_advanced.missing_equipment.join(", ") || "none listed"}.
                    </div>
                  )}

                  {selectedCase.hospital_answer?.limits && (
                    <div className="t-banner warn">
                      <strong>Hospital limits:</strong> {selectedCase.hospital_answer.limits}
                    </div>
                  )}

                  {selectedCase.declined && selectedCase.declined.length > 0 && (
                    <div className="t-fine">
                      Declined earlier: {selectedCase.declined.map((d) => `${d.hospital.name} (${d.reason})`).join(" · ")}
                    </div>
                  )}

                  <div className="t-grid-2" style={{ marginTop: ".6rem" }}>
                    <div>
                      <h4>Ambulance & driver step</h4>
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

                  {selectedCase.readiness && (
                    <div style={{ marginTop: ".75rem" }}>
                      <h4>Receiving hospital readiness (Gate: {selectedCase.readiness.entry_gate || "TBD"})</h4>
                      {selectedCase.readiness.ready ? (
                        <span className="t-chip t-st-ok">✓ Ready</span>
                      ) : (
                        <span className="t-chip t-st-warn">
                          Still arranging: {selectedCase.readiness.missing_text.map((m) => m[lang] || m.en).join(", ")}
                        </span>
                      )}
                    </div>
                  )}

                  {selectedCase.release && (
                    <div className="t-banner info" style={{ marginTop: ".6rem" }}>
                      Driver handover late notice · Freed at: {fmtTime(selectedCase.release.freed_at)}
                      {selectedCase.release.reason ? ` · Reason: ${selectedCase.release.reason}` : ""}
                    </div>
                  )}

                  {showChangeHosp && (
                    <div className="t-panel" style={{ marginTop: ".75rem", background: "var(--t-surface-2)" }}>
                      <h3>Choose another hospital</h3>
                      <label className="t-field">
                        <span>Reason for changing hospital</span>
                        <input value={changeReason} onChange={(e) => setChangeReason(e.target.value)} placeholder="e.g. No answer / declined" />
                        <PrivacyNote options={options} form="change_hospital" field="reason" lang={lang} />
                      </label>
                      {changeShortlist.map((h) => (
                        <div key={h.id} className="t-hosp-card">
                          <div className="t-row-between">
                            <strong>{h.name}</strong>
                            <button type="button" className="small primary" disabled={actionBusy} onClick={() => doChangeHospital(h.id)}>
                              Switch here
                            </button>
                          </div>
                          <EtaCard eta={h.estimate} compact />
                        </div>
                      ))}
                      <button type="button" className="small" onClick={() => setShowChangeHosp(false)}>Close</button>
                    </div>
                  )}

                  {/* API 1.4.0: hide Cancel once the hospital has confirmed the patient */}
                  {selectedCase.status !== "closed" && selectedCase.status !== "closed_unconfirmed" && selectedCase.status !== "cancelled" && !selectedCase.confirmation?.hospital_at && (
                    <div style={{ marginTop: ".85rem" }}>
                      {!showCancel ? (
                        <button type="button" className="danger-outline small" onClick={() => setShowCancel(true)}>Cancel referral</button>
                      ) : (
                        <div className="t-row-wrap">
                          <input
                            style={{ flex: 1, minWidth: "14rem" }}
                            value={cancelReason}
                            onChange={(e) => setCancelReason(e.target.value)}
                            placeholder="Reason to cancel"
                          />
                          <button type="button" className="danger small" disabled={actionBusy} onClick={doCancel}>Confirm cancel</button>
                          <button type="button" className="small" onClick={() => setShowCancel(false)}>Keep</button>
                          <PrivacyNote options={options} form="cancel" field="reason" lang={lang} />
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {mapPins.length > 0 && (
                  <TransferMap roads={roads} pins={mapPins} night={night} height={280} label="Transfer live map" />
                )}

                <TimelineView timeline={timeline} />
                <AuditView entries={audit} />
              </>
            )}
          </div>
        </div>
      )}

      {tab === "times" && <AveragesView data={averages} />}
    </div>
  );
}
