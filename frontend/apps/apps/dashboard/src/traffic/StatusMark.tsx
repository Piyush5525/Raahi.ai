import type { Incident } from '@raahi/shared';
import { Icon } from '../components/icons';
import { groupOf } from './facts';

/** A coloured square with the sign of the state. The words stand beside it. */
export function StatusMark({ i, large }: { i: Incident; large?: boolean }) {
  const group = groupOf(i);
  return <span className={`mark ${group ?? 'old'}${large ? ' large' : ''}`} aria-hidden="true"><Icon name={group ?? 'log'} /></span>;
}
