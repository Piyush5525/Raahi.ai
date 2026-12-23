import { FormEvent, useState } from "react";
import { api, ApiError, Session } from "./api";

export type Tone = "open" | "partial" | "closed" | "uncertain";
const ICON: Record<Tone, string> = { open: "✓", partial: "▲", closed: "✕", uncertain: "?" };

/** A status is always an icon and words, never colour alone. */
export function Badge({ tone, text }: { tone: Tone; text: string }) {
  return (
    <span className={`badge ${tone}`}>
      <span aria-hidden="true">{ICON[tone]}</span> {text}
    </span>
  );
}

export function Login({ title, labels, onDone }: {
  title: string;
  labels: { name: string; password: string; go: string };
  onDone: (s: Session) => void;
}) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onDone(await api<Session>("/login", undefined, { username: name.trim(), password }));
    } catch (x) {
      setError((x as ApiError).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login">
      <h1>{title}</h1>
      <form onSubmit={submit}>
        <label>{labels.name}<input name="username" autoComplete="username" value={name} onChange={(e) => setName(e.target.value)} required /></label>
        <label>{labels.password}<input name="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="primary" disabled={busy}>{labels.go}</button>
      </form>
    </main>
  );
}
