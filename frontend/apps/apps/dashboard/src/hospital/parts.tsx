import type { Raw } from '@raahi/shared';
import { ago } from '../components/ui';
import { NEED, PRIORITY, stage, type Case } from './care';

export const Urgent = ({ c }: { c: Case }) => (c.priority ? <span className={`tag ${c.priority}`}>{PRIORITY[c.priority]}</span> : null);
export const Status = ({ c }: { c: Case }) => { const [text, look] = stage(c); return <span className={`tag s-${look} ${look === 'critical' ? 'critical' : ''}`}>{text}</span>; };
export const needs = (c: Case) => (c.needs ?? []).map(n => (n === 'other' ? c.other_need || 'Other' : NEED[n])).join(', ') || 'Nothing special';
/** What is really known about where an ambulance is. */
export const where = (a: Raw.FleetAmbulance) => { const t = a.tracking; return !t ? (a.lat === null ? 'Position not known' : 'Position known') : t.state === 'live' ? `GPS active${t.accuracy_m ? `, ±${Math.round(t.accuracy_m)} m` : ''}` : t.state === 'stale' ? `${t.connected ? 'GPS signal lost' : 'Disconnected'}. Last seen ${ago(t.age_s)}` : t.state === 'off' ? `GPS tracking off. Last seen ${ago(t.age_s)}` : 'No GPS data yet'; };
