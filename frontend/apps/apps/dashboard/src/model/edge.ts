/** Our own map data ends here (`bbox` in backend/config/gurugram.yaml). West, south, east, north. */
export const LAND = [76.86, 28.31, 77.135, 28.545] as const;
export interface View { center: { lng: number; lat: number }; zoom: number; pitch: number; bearing: number }

const RAD = Math.PI / 180, LENS = 1.5;  // the lens of MapLibre: the camera is 1.5 times the height of the picture away
const north = (lat: number) => 0.5 - Math.log(Math.tan(Math.PI / 4 + (lat * RAD) / 2)) / (2 * Math.PI), south = (y: number) => (Math.atan(Math.exp((0.5 - y) * 2 * Math.PI)) * 2) / RAD - 90;
const BOX = { l: LAND[0] / 360 + 0.5, r: LAND[2] / 360 + 0.5, t: north(LAND[3]), b: north(LAND[1]) };

/** The ground that a picture of w by h pixels shows, around its middle, in shares of the world at zoom 0. */
function ground(w: number, h: number, zoom: number, pitch: number, bearing: number) {
  const f = LENS * h, p = pitch * RAD, a = bearing * RAD, size = 512 * 2 ** zoom, xs: number[] = [], ys: number[] = [];
  for (const up of [h / 2, -h / 2]) {
    const y = (f * up) / Math.max(1, f * Math.cos(p) - up * Math.sin(p)), half = ((w / 2) * (f + y * Math.sin(p))) / f;
    for (const x of [half, -half]) { xs.push((x * Math.cos(a) + y * Math.sin(a)) / size); ys.push((x * Math.sin(a) - y * Math.cos(a)) / size); }
  }
  return { l: Math.min(...xs), r: Math.max(...xs), t: Math.min(...ys), b: Math.max(...ys) };
}

/** The nearest camera to the wanted one that never looks past the end of the map: first flatter, then to the side, then closer. */
export function inside(want: View, w: number, h: number): View {
  if (!w || !h) return want;
  const x = want.center.lng / 360 + 0.5, y = north(want.center.lat), least = Math.min(want.pitch, 28); let { zoom, pitch } = want, g = ground(w, h, zoom, pitch, want.bearing);
  const small = () => g.r - g.l <= BOX.r - BOX.l && g.b - g.t <= BOX.b - BOX.t, here = () => x + g.l >= BOX.l && x + g.r <= BOX.r && y + g.t >= BOX.t && y + g.b <= BOX.b;
  while (pitch > least && !(small() && here())) g = ground(w, h, zoom, pitch = Math.max(least, pitch - 1), want.bearing);
  while (pitch > 0 && !small()) g = ground(w, h, zoom, pitch = Math.max(0, pitch - 1), want.bearing);
  if (!small()) { zoom += Math.log2(Math.max((g.r - g.l) / (BOX.r - BOX.l), (g.b - g.t) / (BOX.b - BOX.t))) + 1e-6; g = ground(w, h, zoom, pitch, want.bearing); }
  const cx = Math.min(BOX.r - g.r, Math.max(BOX.l - g.l, x)), cy = Math.min(BOX.b - g.b, Math.max(BOX.t - g.t, y));
  return { center: { lng: (cx - 0.5) * 360, lat: cy === y ? want.center.lat : south(cy) }, zoom, pitch, bearing: want.bearing };
}
