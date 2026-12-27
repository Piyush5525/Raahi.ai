/** One set of line icons, drawn the same way everywhere. Decorative: the words beside them carry the meaning. */
const PATHS = {
  left: "M20 20v-7a4 4 0 0 0-4-4H6M10 5 6 9l4 4",
  right: "M4 20v-7a4 4 0 0 1 4-4h10M14 5l4 4-4 4",
  uturn: "M7 20V9a5 5 0 0 1 10 0v5M13 11l4 4 4-4",
  continue: "M12 20V4M6 10l6-6 6 6",
  menu: "M4 6h16M4 12h16M4 18h16",
  sound: "M4 9v6h4l5 5V4L8 9H4zM16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12",
  muted: "M4 9v6h4l5 5V4L8 9H4zM16 9l5 6M21 9l-5 6",
  report: "M12 4 2 20h20L12 4zM12 10v4M12 17v.5",
  overview: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
  follow: "M12 3 5 20l7-4 7 4-7-17z",
  open: "M5 13l5 5L19 7",
  partial: "M12 5 3 19h18L12 5z",
  closed: "M6 6l12 12M18 6 6 18",
  uncertain: "M9 9a3 3 0 1 1 4 3c-1 .5-1 1.5-1 2.5M12 18v.5",
  back: "M15 5l-7 7 7 7",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  );
}
