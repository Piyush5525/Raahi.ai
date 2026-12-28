import { errorText, type Session } from '@raahi/shared';
import { useRef, useState, type FormEvent } from 'react';
import { api, SIMULATOR } from '../config';
import { calm } from '../model/engine';
import { CityStage } from './CityStage';

/** Accounts are made by the owner of the server. Making an account, Google and password recovery do not exist there, so they are not offered. */
export function Login({ onDone, note }: { onDone(s: Session): void; note?: string }) {
  const [name, setName] = useState(''), [password, setPassword] = useState(''), [show, setShow] = useState(false), [error, setError] = useState(''), [busy, setBusy] = useState(false), card = useRef<HTMLDivElement>(null);
  const shake = () => { if (!calm()) card.current?.animate({ translate: ['0', '-7px', '5px', '-3px', '1px', '0'] }, { duration: 450, easing: 'ease-in-out' }); };
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const bad = !name.trim() ? 'Enter your user name.' : !password ? 'Enter your password.' : '';
    if (bad) { shake(); return setError(bad); }
    setBusy(true); setError('');
    try { onDone(await api.signIn(name.trim(), password)); } catch (x) { setError(errorText(x)); shake(); setBusy(false); }
  };
  return <main className="login">
    {SIMULATOR && <p className="simonly" role="status">SIMULATION ONLY</p>}
    <div className="loginside">
      <i className="aura" aria-hidden="true" />
      <section className="loginbox"><div className="glass" ref={card}>
        <div className="logo"><img src="./logo.svg" alt="" /><span>RAAHI</span></div>
        <div className="step">
          <h1>Sign in</h1><p>{SIMULATOR ? 'Practice drives with made-up traffic. Sign in as you do in RAAHI. No real record can be seen or changed here.' : 'For hospitals, ambulance crews and traffic staff in Gurugram.'}</p>
          {note && <p className="err" role="status">{note}</p>}
          <form onSubmit={e => void submit(e)} noValidate>
            <label>User name<span className="field"><input autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={64} value={name} onChange={e => setName(e.target.value)} /></span></label>
            <label>Password<span className="field"><input type={show ? 'text' : 'password'} autoComplete="current-password" maxLength={128} value={password} onChange={e => setPassword(e.target.value)} /><button type="button" className="eye" aria-label={show ? 'Hide password' : 'Show password'} aria-pressed={show} onClick={() => setShow(!show)}><Eye off={show} /></button></span></label>
            {error && <p className="err" role="alert">{error}</p>}
            <button className="main" disabled={busy}><span className="roll" key={busy ? 'busy' : 'go'}>{busy && <i className="spin" aria-hidden="true" />}{busy ? 'Please wait' : 'Sign in'}</span></button>
          </form>
          <p className="soft">Need access, or forgot your password? Ask your administrator.</p>
          <p className="soft small">The city is a drawing. Its cars are not real traffic.</p>
        </div>
      </div></section>
    </div>
    <div className="loginmap" aria-hidden="true"><CityStage /></div>
  </main>;
}
const Eye = ({ off }: { off: boolean }) => <svg className="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.600 6.500-10 6.500S2 12 2 12Z" /><circle cx="12" cy="12" r="2.8" />{off && <path d="M4 4l16 16" />}</svg>;
