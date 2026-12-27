import { useEffect, useState } from "react";
import type {
  AuditRow, AveragesOut, CaseOut, Estimate, Lang, LiveEvent, OptionsOut,
  PositionInfo, Text, TimelineOut,
} from "./types";

export function t(val: Text | string | null | undefined, lang: Lang): string {
  if (!val) return "";
  if (typeof val === "string") return val;
  return val[lang] || val.en || val.hi || "";
}

export function optionLabel(list: { id: string; label: Text }[] | undefined, id: string | null | undefined, lang: Lang): string {
  if (!id) return "";
  const hit = list?.find((o) => o.id === id);
  return hit ? t(hit.label, lang) : id.replace(/_/g, " ");
}

export function textHelpFor(options: OptionsOut | null, form: string, field: string, lang: Lang): string {
  const hit = options?.text_help?.find((h) => h.form === form && h.field === field);
  return hit ? t(hit.text, lang) : (lang === "hi"
    ? "मरीज़ का नाम, फ़ोन नंबर या पता न लिखें।"
    : "Do not type the patient's name, phone number or address.");
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function fmtAge(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s}s ago`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ago`;
  return `${Math.floor(m / 60)}h ${m % 60}m ago`;
}

export function fmtDistance(m: number): string {
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`;
}

export function fmtStepName(key: string): string {
  return key.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

/** Counts up position age locally every second while stale or waiting for next packet. */
export function useLiveAge(position: PositionInfo | null | undefined): number | null {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!position) return;
    const id = window.setInterval(() => setTick((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, [position?.at, position?.age_s]);

  if (!position) return null;
  const elapsedSinceRender = Math.max(0, (Date.now() - Date.parse(position.at)) / 1000);
  // Server sends age_s at broadcast time; keep increasing sensibly even with client clock skew.
  void tick;
  return Number.isFinite(elapsedSinceRender)
    ? Math.max(position.age_s, Math.round(elapsedSinceRender))
    : position.age_s;
}

export function SimBadge({ show = true, text = "SIMULATED" }: { show?: boolean | null; text?: string }) {
  if (!show) return null;
  return <span className="t-chip t-sim" title="Simulated demo data — not real patients or ambulances">◆ {text}</span>;
}

export function PrivacyNote({ options, form, field, lang }: {
  options: OptionsOut | null; form: string; field: string; lang: Lang;
}) {
  return <small className="t-privacy">🔒 {textHelpFor(options, form, field, lang)}</small>;
}

export function PriorityBadge({ priority, options, lang }: {
  priority: string | null | undefined; options: OptionsOut | null; lang: Lang;
}) {
  if (!priority) return null;
  const icon = priority === "critical" ? "⚠" : priority === "urgent" ? "▲" : "●";
  return <span className={`t-chip t-prio-${priority}`}>{icon} {optionLabel(options?.priorities, priority, lang)}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, { cls: string; icon: string; label: string }> = {
    open: { cls: "t-st-open", icon: "●", label: "Open" },
    waiting_for_confirmation: { cls: "t-st-warn", icon: "◷", label: "Waiting confirmation" },
    closed: { cls: "t-st-ok", icon: "✓", label: "Closed" },
    closed_unconfirmed: { cls: "t-st-warn", icon: "?", label: "Closed (unconfirmed)" },
    cancelled: { cls: "t-st-bad", icon: "✕", label: "Cancelled" },
    waiting: { cls: "t-st-warn", icon: "◷", label: "Waiting answer" },
    accepted: { cls: "t-st-ok", icon: "✓", label: "Accepted" },
    accepted_with_limits: { cls: "t-st-warn", icon: "▲", label: "Accepted with limits" },
    declined: { cls: "t-st-bad", icon: "✕", label: "Declined" },
  };
  const info = map[status] ?? { cls: "t-st-neutral", icon: "•", label: fmtStepName(status) };
  return <span className={`t-chip ${info.cls}`}>{info.icon} {info.label}</span>;
}

export function EtaCard({ eta, position, compact = false }: {
  eta: Estimate | null | undefined;
  position?: PositionInfo | null;
  compact?: boolean;
}) {
  const age = useLiveAge(position);
  if (!eta) return <p className="t-muted">Arrival estimate not available yet.</p>;
  const notLive = eta.live_position === false || Boolean(position?.stale);
  return (
    <div className={`t-eta ${notLive ? "t-eta-stale" : ""} ${compact ? "t-eta-compact" : ""}`}>
      <div className="t-eta-main">
        <strong>{eta.minutes.toFixed(1)} min</strong>
        <span className="t-eta-range"> ({eta.minutes_low.toFixed(1)}–{eta.minutes_high.toFixed(1)} min · estimate)</span>
        {notLive && <span className="t-chip t-st-stale">◌ not live</span>}
      </div>
      <div className="t-eta-sub">
        <span>{fmtDistance(eta.distance_m)}</span>
        <span> · ETA {fmtTime(eta.arrive_at)}</span>
        {eta.to && <span> · to {eta.to === "pickup" ? "pickup" : "hospital"}</span>}
        {position && age !== null && (
          <span> · {position.stale ? `last seen ${fmtAge(age)}` : `updated ${fmtAge(age)}`}</span>
        )}
      </div>
      {!compact && <div className="t-eta-note">{eta.label}. {eta.how}</div>}
    </div>
  );
}

export function PositionLine({ position }: { position: PositionInfo | null | undefined }) {
  const age = useLiveAge(position);
  if (!position) return <span className="t-muted">No ambulance position yet.</span>;
  return (
    <span className={`t-pos-pill ${position.stale ? "stale" : "live"}`}>
      {position.stale ? "◌ STALE" : "● LIVE"} {position.lat.toFixed(5)}, {position.lon.toFixed(5)}
      {age !== null ? ` · last seen ${fmtAge(age)}` : ""}
      {position.simulated ? " · SIMULATED" : ""}
    </span>
  );
}

export function NextActionBanner({ action, role }: { action: string | null | undefined; role: string }) {
  if (!action) return null;
  const copy: Record<string, { tone: string; text: string }> = {
    choose_another_hospital: { tone: "warn", text: "Your turn: choose another hospital." },
    answer_referral: { tone: "urgent", text: "Your turn: accept or decline this referral." },
    assign_ambulance: { tone: "urgent", text: "Your turn: assign an ambulance." },
    answer_help: { tone: "bad", text: "Urgent: driver requested help. Acknowledge it." },
    free_ambulance: { tone: "warn", text: "Your turn: call the crew first, then free the ambulance." },
    get_ready: { tone: "info", text: "Your turn: prepare the checklist and entry gate." },
    confirm_received: { tone: "urgent", text: "Your turn: confirm the patient has arrived." },
    check_not_arrived: { tone: "bad", text: "ALERT: Receiving hospital reports patient has NOT arrived!" },
    wait_for_hospital: { tone: "warn", text: "Hospital declined — wait for a new hospital before driving there." },
  };
  const info = copy[action] ?? { tone: "info", text: `Next step (${role}): ${fmtStepName(action)}` };
  return <div className={`t-banner ${info.tone}`} role="status"><strong>{info.text}</strong></div>;
}

export function CaseHeader({ c, options, lang }: { c: CaseOut; options: OptionsOut | null; lang: Lang }) {
  return (
    <div className="t-case-head">
      <div className="t-row-wrap">
        <span className="t-code">{c.patient_code || c.id}</span>
        <StatusBadge status={c.status} />
        <PriorityBadge priority={c.priority} options={options} lang={lang} />
        <SimBadge show={c.simulated} />
        {c.hospital_answer?.state === "declined" && <StatusBadge status="declined" />}
        {c.hospital_answer?.state === "accepted_with_limits" && <StatusBadge status="accepted_with_limits" />}
      </div>
      <div className="t-route-line">
        <span>{c.sending_hospital?.name ?? "Sending"}</span>
        <span aria-hidden="true"> → </span>
        <strong>{c.receiving_hospital?.name ?? "Receiving"}</strong>
      </div>
      {c.needs && c.needs.length > 0 && (
        <div className="t-row-wrap">
          {c.needs.map((n) => (
            <span key={n} className="t-chip t-need">
              {optionLabel(options?.needs, n, lang)}
              {n === "other" && c.other_need ? `: ${c.other_need}` : ""}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function TimelineView({ timeline }: { timeline: TimelineOut | null }) {
  if (!timeline) return <p className="t-muted">Loading timeline…</p>;
  return (
    <div className="t-panel">
      <div className="t-row-between">
        <h3>Timeline <SimBadge show={timeline.simulated} /></h3>
        {timeline.total_minutes !== null && <strong>Total: {timeline.total_minutes.toFixed(2)} min</strong>}
      </div>
      <div className="t-handover-grid">
        <div>
          <span className="t-label">Driver tapped "Handover done"</span>
          <strong>{timeline.handover.driver_at ? fmtTime(timeline.handover.driver_at) : "not tapped"}</strong>
        </div>
        <div>
          <span className="t-label">Hospital tapped "Patient received"</span>
          <strong>{timeline.handover.hospital_at ? fmtTime(timeline.handover.hospital_at) : "not confirmed yet"}</strong>
        </div>
      </div>
      <div className="t-grid-2">
        <div>
          <h4>Duration by stage (min)</h4>
          <ul className="t-kv">
            {Object.entries(timeline.minutes).map(([k, v]) => (
              <li key={k} className={timeline.slowest === k ? "t-slowest" : ""}>
                <span>{fmtStepName(k)} {timeline.slowest === k ? " (slowest)" : ""}</span>
                <strong>{v.toFixed(2)} min</strong>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h4>Recorded events</h4>
          <ol className="t-steps-list">
            {timeline.steps.map((s, idx) => (
              <li key={`${s.step}-${s.at}-${idx}`}>
                <span>{fmtStepName(s.step)}{s.attempt > 1 ? ` (attempt ${s.attempt})` : ""}</span>
                <span className="t-muted">{fmtTime(s.at)}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <p className="t-fine">{timeline.note}</p>
      <p className="t-fine">{timeline.time_saved_note}</p>
    </div>
  );
}

export function AuditView({ entries }: { entries: AuditRow[] | null }) {
  if (!entries) return <p className="t-muted">Loading audit log…</p>;
  if (entries.length === 0) return <p className="t-muted">No audit entries yet.</p>;
  return (
    <div className="t-panel">
      <h3>Audit log</h3>
      <div className="t-table-wrap">
        <table className="t-table">
          <thead>
            <tr><th>Time</th><th>Actor</th><th>Role</th><th>Action</th><th>Reason</th></tr>
          </thead>
          <tbody>
            {entries.map((r, i) => (
              <tr key={`${r.at}-${i}`}>
                <td>{fmtTime(r.at)}</td>
                <td>{r.actor}</td>
                <td>{fmtStepName(r.role)}</td>
                <td>{fmtStepName(r.action)}</td>
                <td>{r.reason || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AveragesView({ data }: { data: AveragesOut | null }) {
  if (!data) return <p className="t-muted">Loading average times…</p>;
  const renderBlock = (title: string, block: AveragesOut["simulated"]) => (
    <div className="t-panel">
      <div className="t-row-between">
        <h3>{title}</h3>
        <span className="t-chip t-st-neutral">{block.cases} cases</span>
      </div>
      {block.cases === 0 ? (
        <p className="t-muted">No completed cases yet.</p>
      ) : (
        <ul className="t-kv">
          {Object.entries(block.average_minutes).map(([k, v]) => (
            <li key={k} className={block.slowest === k ? "t-slowest" : ""}>
              <span>{fmtStepName(k)}{block.slowest === k ? " (slowest)" : ""}</span>
              <strong>{v.toFixed(2)} min</strong>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
  return (
    <div>
      <div className="t-grid-2">
        {renderBlock("SIMULATED cases", data.simulated)}
        {renderBlock("Real cases", data.real)}
      </div>
      <p className="t-fine">{data.time_saved_note}</p>
    </div>
  );
}

export function EventFeed({ events, lang }: { events: LiveEvent[]; lang: Lang }) {
  if (events.length === 0) return <p className="t-muted">No live events yet.</p>;
  return (
    <ul className="t-events">
      {events.slice(0, 30).map((ev) => (
        <li key={`${ev.id}-${ev.type}`} className={ev.urgent ? "urgent" : ""}>
          <div className="t-row-between">
            <strong>{ev.urgent ? "⚠ " : ""}{fmtStepName(ev.type)}</strong>
            <span className="t-muted">
              {ev.missed ? "missed · " : ""}{fmtTime(ev.at)}
            </span>
          </div>
          <div>{t(ev.text, lang)}</div>
        </li>
      ))}
    </ul>
  );
}
