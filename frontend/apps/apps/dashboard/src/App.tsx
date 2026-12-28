import type { Session } from '@raahi/shared';
import { useState } from 'react';
import { api } from './config';
import { Dashboard } from './components/Dashboard';
import { Login } from './components/Login';
import { HospitalApp } from './hospital/HospitalApp';

const KEY = 'raahi.session';
const load = (): Session | null => { try { return JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as Session | null; } catch { return null; } };

export function App() {
  const [session, setSession] = useState<Session | null>(() => { const s = load(); api.setToken(s?.token ?? null); return s; });
  const save = (s: Session | null) => { api.setToken(s?.token ?? null); try { if (s) sessionStorage.setItem(KEY, JSON.stringify(s)); else sessionStorage.removeItem(KEY); } catch { /* private window */ } setSession(s); };
  if (!session) return <Login onDone={save} />;
  if (session.role === 'hospital') return <HospitalApp token={session.token} onSignOut={() => save(null)} />;
  if (session.role !== 'reviewer') return <main className="blocked"><h1>Use the phone app</h1><p>Ambulance drivers use RAAHI on Android or iPhone. The web is for hospitals and traffic control.</p><button className="main" onClick={() => save(null)}>Sign out</button></main>;
  return <Dashboard session={session} onSignOut={() => save(null)} />;
}
