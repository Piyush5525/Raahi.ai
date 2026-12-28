import { createContext, useContext } from 'react';

export interface Action { text: string; run(): void }
/** What the bar at the top and the page below it share. */
export interface ShellState {
  night: boolean;
  view: '3d' | 'top'; setView(v: '3d' | 'top'): void;
  /** Name of the hospital of this account, once the server has told it. */
  hospital: string;
  /** The live map rides behind the chosen ambulance. */
  follow: boolean; setFollow(on: boolean): void;
  /** Whether there is an ambulance to follow. */
  canFollow: boolean; setCanFollow(yes: boolean): void;
  query: string; setQuery(text: string): void;
  /** The main button of the page, in the bar at the top. */
  action: Action | null; setAction(a: Action | null): void;
}
const nothing = () => {};
export const ShellContext = createContext<ShellState>({ night: false, view: '3d', setView: nothing, hospital: '', follow: false, setFollow: nothing, canFollow: false, setCanFollow: nothing, query: '', setQuery: nothing, action: null, setAction: nothing });
export const useShell = () => useContext(ShellContext);

/** Decoration only, so screen readers skip it. */
export function AmbulancePicture({ className }: { className?: string }) {
  const { night } = useShell();
  return <img className={className} src={`./images/ambulance-${night ? 'night' : 'day'}.webp`} width={697} height={454} alt="" />;
}
