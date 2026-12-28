import { iconPath } from '../components/icons';
const MORE = { ambulance: 'M2 6h12v11H2zM14 10h4l4 4v3h-8zM7 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4M18 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4', person: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4 21c1-9 15-9 16 0' } as const;
const SHARED = ['cube', 'top', 'sun', 'moon', 'plus', 'minus', 'turn', 'home', 'out', 'list'] as const;
export type HIcon = keyof typeof MORE | (typeof SHARED)[number];
export const I = ({ name }: { name: HIcon }) => <svg className="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={name in MORE ? MORE[name as keyof typeof MORE] : iconPath(name as (typeof SHARED)[number])} /></svg>;
