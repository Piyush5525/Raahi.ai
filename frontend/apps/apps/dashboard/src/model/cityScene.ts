import type { LngLat } from '@raahi/shared';
import { goalOf, type Camera, type CityTrip, type MapEngine, type Move, type Scene } from './engine';
import { ThreeCity } from './threeCity';

/** The one vehicle of a page that shows a single drive: the driver's own page, the practice drive and the simulation. */
const OWN = 'own';
const SAME: (keyof Scene)[] = ['trips', 'lines'];

/** The 3D city of the design, as one of the maps of the app. The roads are real; its buildings and trees are decoration. */
export class CityScene implements MapEngine {
  private city: ThreeCity;
  private was: Scene | null = null;

  constructor(el: HTMLElement, start: Camera, night: boolean, view: '3d' | 'top', onLost: () => void) {
    this.city = new ThreeCity(
      el, id => this.was?.onPick('incident', id), id => this.was?.onPick('hospital', id), onLost,
      p => this.was?.onPlace(p), id => { if (!this.was?.onLine) return false; this.was.onLine(id); return true; },
    );
    this.city.setNight(night);
    this.city.setView(view);
    this.city.look(start);
  }

  setScene(s: Scene) {
    const was = this.was, first = !was;
    this.was = s;
    if (first || was.hospitals !== s.hospitals) this.city.setHospitals(s.hospitals);
    const vehicle = (c: Scene['car']) => (c ? `${c.lost}|${c.big}|${c.small}` : '');
    if (first || SAME.some(k => was[k] !== s[k]) || vehicle(was.car) !== vehicle(s.car)) {
      const own = ownTrip(s);
      this.city.setTrips(own ? [...s.trips, own] : s.trips, id => this.was?.onPick('trip', id));
    } else if (s.car && was.car !== s.car) this.city.moveTrip(OWN, s.car.at, s.car.heading);
    if (first || was.lines !== s.lines) this.city.setLines(s.lines.filter(l => !l.id.startsWith('ahead')), s.behind ?? null);
    else if (was.behind !== s.behind) this.city.setBehind(s.behind ?? null);
    if (first || was.incidents !== s.incidents || was.selected !== s.selected) this.city.setData(s.incidents, s.selected);
    if (first || was.features !== s.features) this.city.setAreas(outlines(s.features));
    const goal = s.pin ?? goalOf(s), old = was && (was.pin ?? goalOf(was));
    if (first || String(goal) !== String(old)) this.city.setGoals(goal ? [goal] : []);
    if (s.follow && s.car && (first || !was.follow || !was.car)) this.city.follow(OWN);
    else if (was?.follow && !s.follow) this.city.release();
    if (first || was.traffic !== s.traffic) s.onTraffic({ state: 'nothing', at: 0 });
  }
  setNight(night: boolean) { this.city.setNight(night); }
  setView(v: '3d' | 'top') { this.city.setView(v); }
  focus(p: LngLat, zoom?: number) { this.city.focus(p, zoom); }
  fit(points: LngLat[]) { if (points.length) this.city.fit(points); }
  follow(id: string | null) { this.city.follow(id); }
  move(m: Move) { this.city.move(m); }
  camera() { return this.city.camera(); }
  look(c: Camera) { this.city.look(c); }
  destroy() { this.city.destroy(); }
}

function ownTrip(s: Scene): CityTrip | null {
  const main = s.lines.find(l => l.tone === 'main' && l.line.length > 1);
  if (!main && !s.car) return null;
  const to = main?.line[main.line.length - 1] ?? s.car!.at;
  return { id: OWN, line: main?.line ?? [], traffic: main?.traffic, at: s.car?.at ?? null, to, label: s.car?.big ? `${s.car.big}${s.car.small ? `, ${s.car.small}` : ''}` : 'Ambulance', on: true, urgent: false, old: !!s.car?.lost, heading: s.car?.heading, big: s.car?.big, small: s.car?.small, behind: !!s.behind };
}
/** Lines and outlines of a hospital site. */
function outlines(g: Scene['features']): LngLat[][] {
  return (g?.features ?? []).flatMap(f => {
    const c = f.geometry.coordinates as unknown;
    return f.geometry.type === 'Polygon' ? (c as LngLat[][]) : f.geometry.type === 'LineString' ? [c as LngLat[]] : f.geometry.type === 'MultiPolygon' ? (c as LngLat[][][]).flat() : [];
  });
}
