import { type Transfer, type Urgency, URGENCY_LABEL } from '@raahi/shared';
import { Alert, Linking } from 'react-native';
import { Tag } from '../components/ui';

export const UrgencyTag = ({ u }: { u: Urgency }) => <Tag text={URGENCY_LABEL[u]} tone={u === 'critical' ? 'critical' : u === 'urgent' ? 'warn' : 'plain'} />;
export const who = (t: Transfer) => `${t.patient.name}, ${t.patient.age}`;
export const asRoute = (t: Transfer) => ({ id: t.id, via: '', geometry: t.geometry, steps: [], distanceKm: t.kmLeft, etaMinutes: t.minutesLeft, restrictions: [] });
export const call = (phone: string, name: string) => { if (phone) void Linking.openURL(`tel:${phone}`); else Alert.alert(`Call ${name}`, 'No phone number has been added yet.'); };
export const time = (iso?: string) => { if (!iso) return '--:--'; const d = new Date(iso); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
