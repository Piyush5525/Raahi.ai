import { useEffect, useMemo, useState } from "react";
import { transferApi, TransferApiError } from "./api";
import { EtaCard, fmtAge, fmtStepName, fmtTime, PositionLine, SimBadge, t, useLiveAge } from "./components";
import { TransferMap, type MapCircle, type MapPin } from "./TransferMap";
import type { AlertIn, AlertOut, Lang } from "./types";

export function AuthorityView({
  token, roads, alerts, selectedAlertId, onSelectAlert, onRefreshAlerts, onAlertUpdated, night, lang,
}: {
  token: string;
  roads: unknown;
  alerts: AlertOut[];
  selectedAlertId: string | null;
  onSelectAlert: (id: string | null) => void;
  onRefreshAlerts: (openOnly: boolean) => Promise<void>;
  onAlertUpdated: (a: AlertOut) => void;
  night: boolean;
  lang: Lang;
}) {
  const [openOnly, setOpenOnly] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    void onRefreshAlerts(openOnly);
  }, [openOnly]);

  const selected = useMemo(
    () => alerts.find((a) => a.id === selectedAlertId) ?? alerts[0] ?? null,
    [alerts, selectedAlertId],
  );
  const liveAge = useLiveAge(selected?.position);

  const activePublic = useMemo(
    () => [...(selected?.public ?? [])].reverse().find((p) => p.state === "active") ?? null,
    [selected],
  );

  async function act(action: AlertIn["action"]) {
    if (!selected) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await transferApi.alertAction(token, selected.id, { action });
      onAlertUpdated(updated);
      setNotice(`Done: ${fmtStepName(action)}.`);
    } catch (e) {
      setError((e as TransferApiError).message);
    } finally {
      setBusy(false);
    }
  }

  const pins: MapPin[] = useMemo(() => {
    if (!selected?.position) return [];
    return [{
      id: selected.ambulance,
      lat: selected.position.lat,
      lon: selected.position.lon,
      kind: "ambulance",
      stale: selected.position.stale,
      label: selected.ambulance,
      text: `${selected.ambulance}${selected.position.stale && liveAge !== null ? ` (${fmtAge(liveAge)})` : ""}`,
    }];
  }, [selected, liveAge]);

  const circle: MapCircle | null = activePublic
    ? { lat: activePublic.area.lat, lon: activePublic.area.lon, radius_m: activePublic.area.radius_m, label: activePublic.road ?? "Alert area" }
    : null;

  return (
    <div>
      <div className="t-row-between" style={{ marginBottom: ".75rem" }}>
        <h2>Traffic police emergencies (no patient details)</h2>
        <div className="t-row-wrap">
          <button type="button" className="small" aria-pressed={openOnly} onClick={() => setOpenOnly(true)}>Running</button>
          <button type="button" className="small" aria-pressed={!openOnly} onClick={() => setOpenOnly(false)}>Include ended</button>
        </div>
      </div>

      {error && <div className="t-banner bad" role="alert">{error}</div>}
      {notice && <div className="t-banner ok" role="status">{notice}</div>}

      <div className="t-split">
        <div className="t-case-list">
          {alerts.length === 0 && <div className="t-panel"><p className="t-muted">No emergency alerts right now.</p></div>}
          {alerts.map((a) => (
            <button
              key={a.id}
              className="t-case-item"
              aria-current={selected?.id === a.id}
              onClick={() => onSelectAlert(a.id)}
            >
              <div className="t-row-between">
                <strong>{a.ambulance}</strong>
                <span className="t-fine">{fmtTime(a.informed_at)}</span>
              </div>
              <div className="t-fine">
                {a.route_area.direction ? `Heading ${t(a.route_area.direction.text, lang)}` : "Direction pending"}
              </div>
              <div className="t-row-wrap" style={{ marginTop: ".25rem" }}>
                <span className={`t-chip ${a.ended_at ? "t-st-neutral" : a.state === "clearing" ? "t-st-ok" : "t-st-warn"}`}>
                  {a.ended_at ? "Ended" : fmtStepName(a.state)}
                </span>
                <span className="t-chip t-st-neutral">Public: {fmtStepName(a.public_approval.state)}</span>
              </div>
            </button>
          ))}
        </div>

        <div>
          {!selected ? (
            <div className="t-panel"><p className="t-muted">Select an emergency alert.</p></div>
          ) : (
            <>
              <div className="t-panel">
                <div className="t-row-between">
                  <h3>{selected.ambulance} · {selected.id} <SimBadge show={selected.simulated} /></h3>
                  <span className={`t-chip ${selected.ended_at ? "t-st-neutral" : "t-prio-critical"}`}>
                    {selected.ended_at ? "Emergency ended" : fmtStepName(selected.state)}
                  </span>
                </div>
                <p>
                  <strong>Direction:</strong> {selected.route_area.direction ? t(selected.route_area.direction.text, lang) : "Unknown"} ·{" "}
                  <strong>Estimated roads:</strong> {selected.route_area.roads.join(", ") || "Calculating"}
                </p>
                <p className="t-fine">{selected.route_area.note}</p>

                <div className="t-grid-2" style={{ marginTop: ".5rem" }}>
                  <PositionLine position={selected.position} />
                  <EtaCard eta={selected.eta} position={selected.position} compact />
                </div>

                {!selected.ended_at && (
                  <div className="t-row-wrap" style={{ marginTop: ".85rem" }}>
                    {selected.state === "informed" && (
                      <button type="button" className="primary" disabled={busy} onClick={() => void act("acknowledge")}>
                        Acknowledge
                      </button>
                    )}
                    {selected.state === "acknowledged" && (
                      <button type="button" className="primary" disabled={busy} onClick={() => void act("clearing")}>
                        We are clearing the way
                      </button>
                    )}
                  </div>
                )}
              </div>

              <div className="t-panel">
                <div className="t-row-between">
                  <h3>Public corridor alerts <SimBadge text="SIMULATED — 0 people reached" /></h3>
                  <span className="t-chip t-st-neutral">State: {fmtStepName(selected.public_approval.state)}</span>
                </div>

                {!selected.ended_at && (
                  <div className="t-row-wrap" style={{ margin: ".5rem 0" }}>
                    {selected.public_approval.state === "not_approved" && (
                      <button type="button" className="accent" disabled={busy} onClick={() => void act("approve_public")}>
                        Approve public alerts for this trip
                      </button>
                    )}
                    {selected.public_approval.state === "needs_approval" && (
                      <button type="button" className="warn-btn" disabled={busy} onClick={() => void act("approve_public")}>
                        Destination changed — Approve again
                      </button>
                    )}
                    {selected.public_approval.state === "approved" && (
                      <>
                        <button type="button" className="warn-btn" disabled={busy} onClick={() => void act("pause_public")}>Pause</button>
                        <button type="button" className="danger-outline" disabled={busy} onClick={() => void act("stop_public")}>Stop</button>
                      </>
                    )}
                    {selected.public_approval.state === "paused" && (
                      <>
                        <button type="button" className="primary" disabled={busy} onClick={() => void act("resume_public")}>Go on</button>
                        <button type="button" className="danger-outline" disabled={busy} onClick={() => void act("stop_public")}>Stop</button>
                      </>
                    )}
                    {selected.public_approval.state === "stopped" && (
                      <button type="button" className="small" disabled={busy} onClick={() => void act("approve_public")}>Approve again</button>
                    )}
                  </div>
                )}

                {selected.public_approval.state === "approved" && !activePublic && (
                  <div className="t-banner info">Approved — waiting until the ambulance drives and its direction is clear.</div>
                )}

                <div className="t-grid-2" style={{ marginTop: ".6rem" }}>
                  <div>
                    {pins.length > 0 ? (
                      <TransferMap roads={roads} pins={pins} circle={circle} night={night} height={290} label="Emergency alert corridor map" />
                    ) : (
                      <p className="t-muted">Waiting for ambulance position to display map.</p>
                    )}
                  </div>

                  <div>
                    <div className="t-phone-preview">
                      <div className="t-row-between" style={{ marginBottom: ".4rem" }}>
                        <strong style={{ fontSize: ".85rem" }}>Phone preview</strong>
                        <SimBadge text="SIMULATED" />
                      </div>
                      <div className="t-phone-screen">
                        {activePublic ? (
                          <>
                            <div className="t-chip t-prio-critical" style={{ marginBottom: ".35rem" }}>
                              ⚠ Emergency corridor · {activePublic.area.radius_m} m
                            </div>
                            <p><strong>{activePublic.road || "Road ahead"}</strong></p>
                            <p>{t(activePublic.text, lang)}</p>
                            <p className="t-fine">
                              Moves: {activePublic.moves ?? 0} · Channel: {activePublic.sent.channel} · People reached: {activePublic.sent.people_reached}
                            </p>
                          </>
                        ) : (
                          <p className="t-muted">No active public alert area right now.</p>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {selected.public.length > 0 && (
                  <div style={{ marginTop: ".75rem" }}>
                    <h4>Alert history</h4>
                    <ul className="t-events">
                      {[...selected.public].reverse().map((p) => (
                        <li key={p.id}>
                          <div className="t-row-between">
                            <strong>{p.road || "Road ahead"} ({p.id})</strong>
                            <span className="t-chip t-st-neutral">{p.state}</span>
                          </div>
                          <div className="t-fine">
                            Started {fmtTime(p.started_at)}
                            {p.ended_at ? ` · Ended ${fmtTime(p.ended_at)} (${p.end_reason || "ended"})` : ` · ${p.moves ?? 0} move(s)`}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
