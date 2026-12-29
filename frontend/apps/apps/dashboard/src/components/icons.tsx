import type { ReportStage, RoadStatus } from '@raahi/shared';
import { STAGE_LABEL, STATUS_LABEL } from '@raahi/shared';

const P = {
  open: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12l3 3 5-6', partial: 'M12 3 22 20H2zM12 10v4M12 17h.01', closed: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M7 12h10', uncertain: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7M12 17h.01',
  camera: 'M5 7h8a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2M15 11l6-3v8l-6-3', list: 'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01', feed: 'M5 19h.01M4 12a8 8 0 0 1 8 8M4 5a15 15 0 0 1 15 15', road: 'M7 21 10 3M17 21 14 3M12 6v2M12 12v2M12 18v2',
  cube: 'm12 3 8 4.5v9L12 21l-8-4.500v-9zM12 12l8-4.500M12 12v9M12 12 4 7.500', top: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z', moon: 'M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z', sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2',
  ambulance: 'M2 6h12v11H2zM14 10h4l4 4v3h-8zM7 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4M18 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4', person: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4 21c1-9 15-9 16 0', route: 'M6 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4M18 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4M8 19h7a4 4 0 0 0 0-8H9a4 4 0 0 1 0-8h7', bell: 'M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 21h4', play: 'M7 4v16l13-8z', pause: 'M8 5v14M16 5v14', hospital: 'M4 21V6l8-3 8 3v15zM12 8v6M9 11h6',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16.2 16.2 21 21', more: 'M5 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2M12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2M19 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2',
  layers: 'm12 3 9 5-9 5-9-5zM3 12.5l9 5 9-5M3 17l9 5 9-5', aim: 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14M12 2v5M12 17v5M2 12h5M17 12h5', chart: 'M4 20V10M10 20V4M16 20v-7M21 20H3', bed: 'M3 18v-7h18v7M3 14h18M6 11V7h6v4', back: 'm15 5-7 7 7 7', wide: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5',
  sound: 'M4 9v6h4l5 4V5L8 9zM17 8a6 6 0 0 1 0 8M20 5a10 10 0 0 1 0 14', muted: 'M4 9v6h4l5 4V5L8 9zM17 9l5 6M22 9l-5 6', gate: 'M4 21V7M20 21V7M4 10h16M4 16h16M9 10v6M15 10v6', stop: 'M7 7h10v10H7z',
  compass: 'M12 2.500 8 13h8zM8 13l4 8.500 4-8.500', flask: 'M9 3h6M10 3v6L4.500 18.500A1.700 1.700 0 0 0 6 21h12a1.700 1.700 0 0 0 1.500-2.500L14 9V3M7.500 15h9', plus: 'M12 5v14M5 12h14', minus: 'M5 12h14', turn: 'M20 11a8 8 0 1 0-2 6M20 5v6h-6', home: 'm4 11 8-7 8 7v9H4zM10 20v-6h4v6', out: 'M10 4H5v16h5M14 8l4 4-4 4M18 12H9', signal: 'M10 2h4a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2M12 7h.01M12 12h.01M12 17h.01', log: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2',
} as const;
export type IconName = keyof typeof P;
export const iconPath = (n: IconName) => P[n];
export const Icon = ({ name }: { name: IconName }) => <svg className="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={P[name]} /></svg>;
/** Colour, icon and words together, so nothing depends on colour alone. */
export const StatusChip = ({ status, text }: { status: RoadStatus; text?: string }) => <span className={`st ${status}`}><Icon name={status} />{text ?? STATUS_LABEL[status]}</span>;
const LOOK: Record<ReportStage, RoadStatus> = { unverified: 'uncertain', disagree: 'partial', uncertain: 'uncertain', open: 'open', partial: 'partial', closed: 'closed', reopened: 'open', over: 'uncertain' };
/** Where a report stands: only reported, checked, or decided. */
export const StageChip = ({ stage }: { stage: ReportStage }) => <span className="stagechip" data-stage={stage}><StatusChip status={LOOK[stage]} text={STAGE_LABEL[stage]} /></span>;
