import { cleanPhone, codeError, errorText, newPasswordError, phoneError, type Session } from '@raahi/shared';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { api, GOOGLE_CLIENT_ID, IS_DESKTOP, MAPBOX_TOKEN } from '../config';
import { CityStage } from './CityStage';

type Step = 'in' | 'forgot' | 'code' | 'password';
interface GoogleId { accounts: { id: { initialize(o: { client_id: string; callback(r: { credential: string }): void }): void; renderButton(el: HTMLElement, o: object): void } } }

export function Login({ onDone }: { onDone(s: Session): void }) {
  const [step, setStep] = useState<Step>('in'), [phone, setPhone] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState('');
  const [show, setShow] = useState(false), [error, setError] = useState(''), [busy, setBusy] = useState(false), [wait, setWait] = useState(0), reset = useRef('');
  const card = useRef<HTMLDivElement>(null);
  const shake = () => { if (!matchMedia('(prefers-reduced-motion: reduce)').matches) card.current?.animate({ translate: ['0', '-7px', '5px', '-3px', '1px', '0'] }, { duration: 450, easing: 'ease-in-out' }); };
  const go = (s: Step) => { setStep(s); setError(''); setPassword(''); setCode(''); };
  useEffect(() => { if (wait <= 0) return; const t = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(t); }, [wait]);

  const run = async (f: () => Promise<void>) => { setBusy(true); setError(''); try { await f(); } catch (e) { setError(errorText(e)); shake(); } finally { setBusy(false); } };
  const sendCode = () => run(async () => { await api.requestResetCode(cleanPhone(phone)); setWait(30); setStep('code'); });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const bad = step === 'in' ? phoneError(phone) || (password ? '' : 'Enter your password.') : step === 'forgot' ? phoneError(phone) : step === 'code' ? codeError(code) : newPasswordError(password);
    if (bad) { shake(); return setError(bad); }
    if (step === 'in') void run(async () => onDone(await api.signIn(cleanPhone(phone), password)));
    if (step === 'forgot') void sendCode();
    if (step === 'code') void run(async () => { reset.current = (await api.verifyResetCode(cleanPhone(phone), code)).resetToken; go('password'); });
    if (step === 'password') void run(async () => onDone(await api.setPassword(reset.current, password)));
  };
  const phoneField = <label>Phone number<span className="field"><span>+91</span><input type="tel" inputMode="numeric" autoComplete="tel-national" placeholder="98765 43210" value={phone} onChange={e => setPhone(e.target.value)} /></span></label>;
  const passField = (label: string, auto: string) => <label>{label}<span className="field"><input type={show ? 'text' : 'password'} autoComplete={auto} value={password} onChange={e => setPassword(e.target.value)} /><button type="button" className="eye" aria-label={show ? 'Hide password' : 'Show password'} aria-pressed={show} onClick={() => setShow(!show)}><Eye off={show} /></button></span></label>;
  const title = { in: 'Operator sign in', forgot: 'Reset your password', code: 'Enter the code', password: 'Set a new password' }[step];
  const action = { in: 'Sign in', forgot: 'Send code', code: 'Check code', password: 'Save password' }[step];

  return <main className="login">
    <div className="loginside">
    <i className="aura" aria-hidden="true" />
    <section className="loginbox">
      <div className="glass" ref={card}>
        <div className="logo"><img src="./logo.svg" alt="" /><span>RAAHI</span></div>
        <div className="step" key={step}>
          <h1>{title}</h1>
          {step === 'in' && <><p>For authorised traffic staff.</p><GoogleButton onToken={t => void run(async () => onDone(await api.signInWithGoogle(t)))} /><div className="or">or use your phone</div></>}
          {step === 'forgot' && <p>We'll text a 6-digit code to your phone.</p>}
          {step === 'code' && <p>Sent to +91 {phone}.</p>}
          <form onSubmit={submit} noValidate>
            {(step === 'in' || step === 'forgot') && phoneField}
            {step === 'in' && passField('Password', 'current-password')}
            {step === 'code' && <label>6-digit code<input className="otp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} autoFocus onChange={e => setCode(e.target.value.replace(/\D/g, ''))} /></label>}
            {step === 'password' && <>{passField('New password', 'new-password')}<p className="soft">At least 8 characters.</p></>}
            {error && <p className="err" role="alert">{error}</p>}
            <button className="main" disabled={busy}><span className="roll" key={busy ? 'busy' : action}>{busy && <i className="spin" aria-hidden="true" />}{busy ? 'Please wait' : action}</span></button>
          </form>
          {step === 'in' && <><button className="link" onClick={() => go('forgot')}>Forgot password</button><p className="soft">Need access? Ask your administrator to add you as a reviewer.</p></>}
          {step === 'code' && <div className="two"><button className="link" disabled={wait > 0 || busy} onClick={() => void sendCode()}>{wait > 0 ? `Send again in ${wait} s` : 'Send again'}</button><button className="link" onClick={() => go('forgot')}>Change number</button></div>}
          {step === 'forgot' && <button className="link" onClick={() => go('in')}>Back to sign in</button>}
        </div>
      </div>
    </section>
    </div>
    <div className="loginmap" aria-hidden="true"><CityStage token={MAPBOX_TOKEN} incidents={[]} selected="" view="3d" night={false} onSelect={() => {}} still /></div>
  </main>;
}

const Eye = ({ off }: { off: boolean }) => <svg className="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.600 6.500-10 6.500S2 12 2 12Z" /><circle cx="12" cy="12" r="2.8" />{off && <path d="M4 4l16 16" />}</svg>;
const GoogleMark = () => <svg className="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true"><path d="M19 6.5A8.5 8.5 0 1 0 20.500 12H12" /></svg>;

/** Google draws and secures its own button. The backend must verify the token it returns. */
function GoogleButton({ onToken }: { onToken(t: string): void }) {
  const box = useRef<HTMLDivElement>(null), cb = useRef(onToken), [note, setNote] = useState('');
  cb.current = onToken;
  const real = !!GOOGLE_CLIENT_ID && !IS_DESKTOP;
  useEffect(() => {
    if (!real) return;
    const s = document.createElement('script');
    s.src = 'https://accounts.google.com/gsi/client'; s.async = true;
    s.onload = () => { const g = (window as unknown as { google: GoogleId }).google; g.accounts.id.initialize({ client_id: GOOGLE_CLIENT_ID, callback: r => cb.current(r.credential) }); if (box.current) g.accounts.id.renderButton(box.current, { theme: 'outline', size: 'large', width: Math.min(320, box.current.clientWidth), text: 'continue_with' }); };
    s.onerror = () => setNote('Google sign-in could not load. Use your phone number.');
    document.head.append(s);
    return () => s.remove();
  }, [real]);
  if (real) return <div><div ref={box} className="gbox" />{note && <p className="err">{note}</p>}</div>;
  const why = IS_DESKTOP ? 'Google sign-in in the desktop app needs a sign-in page on the backend. Use your phone number for now.' : 'Google sign-in is not set up yet. Use your phone number for now.';
  return <><button className="google" onClick={() => setNote(why)}><GoogleMark />Continue with Google</button>{note && <p className="err" role="alert">{note}</p>}</>;
}
