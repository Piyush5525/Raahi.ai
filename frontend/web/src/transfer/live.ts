import { useEffect, useRef, useState } from "react";
import { wsUrl } from "./api";
import type { Estimate, Lang, LiveEvent, LiveMessage, PositionInfo } from "./types";

export type LiveStatus = "connecting" | "live" | "lost";

let audioCtx: AudioContext | null = null;

export function playAlertBeep() {
  try {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    audioCtx ??= new Ctx();
    if (audioCtx.state === "suspended") void audioCtx.resume();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(784, audioCtx.currentTime);
    osc.frequency.setValueAtTime(1046, audioCtx.currentTime + 0.14);
    gain.gain.setValueAtTime(0.18, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.45);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.46);
  } catch {
    // browsers may block audio before interaction
  }
}

export function speakText(text: string, lang: Lang) {
  try {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang === "hi" ? "hi-IN" : "en-IN";
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  } catch {
    // ignore speech errors
  }
}

export interface LiveHandlers {
  onEvent: (event: LiveEvent) => void;
  onPosition: (msg: { case_id?: string; alert_id?: string; position: PositionInfo | null; eta: Estimate | null }) => void;
  onReconnect: () => void;
  onAuthLost: () => void;
}

/** Connects to /api/live with heartbeat detection, reconnect with `after`, and single-sound missed batching. */
export function useLiveSocket(
  token: string | null,
  soundOn: boolean,
  lang: Lang,
  handlers: LiveHandlers,
): LiveStatus {
  const [status, setStatus] = useState<LiveStatus>("connecting");
  const handlersRef = useRef(handlers);
  const soundRef = useRef(soundOn);
  const langRef = useRef(lang);
  handlersRef.current = handlers;
  soundRef.current = soundOn;
  langRef.current = lang;

  useEffect(() => {
    if (!token) return;
    let closed = false;
    let ws: WebSocket | null = null;
    let lastId: number | undefined = undefined;
    let connectedBefore = false;
    let retryMs = 1000;
    let retryTimer: number | null = null;
    let deadTimer: number | null = null;
    let missedSoundTimer: number | null = null;
    let missedUrgent = false;

    const clearDead = () => {
      if (deadTimer !== null) window.clearTimeout(deadTimer);
      deadTimer = null;
    };

    const bumpDead = () => {
      clearDead();
      deadTimer = window.setTimeout(() => {
        if (closed) return;
        setStatus("lost");
        try { ws?.close(); } catch { /* ignore */ }
      }, 12000);
    };

    const scheduleReconnect = () => {
      if (closed || retryTimer !== null) return;
      setStatus("lost");
      const wait = retryMs;
      retryMs = Math.min(retryMs * 1.5, 5000);
      retryTimer = window.setTimeout(() => {
        retryTimer = null;
        connect();
      }, wait);
    };

    const connect = () => {
      if (closed) return;
      setStatus(connectedBefore ? "lost" : "connecting");
      try {
        ws = new WebSocket(wsUrl());
      } catch {
        scheduleReconnect();
        return;
      }

      ws.onopen = () => {
        if (closed) { ws?.close(); return; }
        retryMs = 1000;
        const auth: { token: string; after?: number } = { token };
        if (lastId !== undefined) auth.after = lastId;
        ws?.send(JSON.stringify(auth));
        bumpDead();
      };

      ws.onmessage = (ev) => {
        if (closed) return;
        bumpDead();
        let msg: LiveMessage;
        try {
          msg = JSON.parse(ev.data) as LiveMessage;
        } catch {
          return;
        }
        if (msg.type === "hello") {
          setStatus("live");
          if (lastId === undefined) lastId = msg.last_id;
          if (connectedBefore) handlersRef.current.onReconnect();
          connectedBefore = true;
          return;
        }
        if (msg.type === "ping") return;
        if (msg.type === "position") {
          handlersRef.current.onPosition(msg);
          return;
        }
        const event = msg as LiveEvent;
        if (typeof event.id === "number") {
          lastId = lastId === undefined ? event.id : Math.max(lastId, event.id);
        }
        handlersRef.current.onEvent(event);

        // EVENTS.md: public_alert_moved never plays sound; missed events play at most ONE sound together.
        const shouldSound = soundRef.current && event.urgent && event.type !== "public_alert_moved";
        if (shouldSound) {
          if (event.missed) {
            missedUrgent = true;
            if (missedSoundTimer === null) {
              missedSoundTimer = window.setTimeout(() => {
                missedSoundTimer = null;
                if (missedUrgent && soundRef.current) playAlertBeep();
                missedUrgent = false;
              }, 250);
            }
          } else {
            playAlertBeep();
            const spoken = event.text?.[langRef.current] || event.text?.en;
            if (spoken && (event.type === "job_assigned" || event.type === "hospital_changed" || event.type === "driver_handover_reminder" || event.type === "patient_not_arrived" || event.type === "help_needed")) {
              speakText(spoken, langRef.current);
            }
          }
        }
      };

      ws.onclose = (ev) => {
        clearDead();
        if (closed) return;
        if (ev.code === 1008) {
          handlersRef.current.onAuthLost();
          return;
        }
        scheduleReconnect();
      };

      ws.onerror = () => {
        setStatus("lost");
      };
    };

    connect();
    return () => {
      closed = true;
      clearDead();
      if (retryTimer !== null) window.clearTimeout(retryTimer);
      if (missedSoundTimer !== null) window.clearTimeout(missedSoundTimer);
      try { ws?.close(); } catch { /* ignore */ }
    };
  }, [token]);

  return status;
}
