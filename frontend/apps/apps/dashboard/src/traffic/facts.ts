import type { Incident, ReportStage, RoadStatus } from '@raahi/shared';

/** What a decision does for the drivers. */
export const EFFECT: Record<RoadStatus, string> = {
  open: 'Vehicles can pass. Drivers keep their route.',
  partial: 'Drivers hear a warning. Their route stays.',
  closed: 'This direction is left out of every route. Drivers who would pass here get another way.',
  uncertain: 'Drivers hear a warning marked as unconfirmed. Their route stays.',
};
/** What the stage of a report means, in one line. */
export const MEANS: Record<ReportStage, string> = {
  unverified: 'Nobody has checked it. It changes no route.', disagree: 'The reports contradict each other. Check before you decide.',
  uncertain: 'Checked, but still not certain. Drivers get a warning.', open: 'Checked: vehicles can pass.', partial: 'Vehicles can pass with care. Routes stay.',
  closed: 'RAAHI’s own routes go around it until it is reopened.', reopened: 'It was closed and is open again.', over: 'Old or withdrawn. It has no effect.',
};
export const heard = (i: Incident) => (i.stage === 'over' ? MEANS.over : EFFECT[i.status]);
/** Four groups for the counts and the marks. An old report belongs to none of them. */
export const groupOf = (i: Incident): RoadStatus | null => (i.stage === 'over' ? null : i.stage === 'closed' || i.stage === 'partial' ? i.stage : i.stage === 'open' || i.stage === 'reopened' ? 'open' : i.stage ? 'uncertain' : i.status);
export const newest = (i: Incident) => i.evidence.reduce((a, e) => (e.at > a ? e.at : a), i.evidence[0]?.at ?? '');
export const waitingFirst = (a: Incident, b: Incident) => Number(b.needsReview) - Number(a.needsReview) || newest(b).localeCompare(newest(a));
/** The place of a report in words, without the road itself. */
export const placeOf = (i: Incident) => [i.junction !== i.road && i.junction, i.direction, i.towards && `towards ${i.towards}`].filter(Boolean).join(', ');
