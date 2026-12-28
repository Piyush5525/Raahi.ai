import type { LngLat } from '@raahi/shared';
import type { Camera, MapEngine, Move, Scene } from './engine';
import { ThreeCity } from './threeCity';

/** The 3D city of the live map, as one of the maps of the app. The roads are real; its buildings and trees are decoration. */
export class CityScene implements MapEngine {
  private city: ThreeCity;
  private was: Scene | null = null;

  constructor(el: HTMLElement, start: Camera, night: boolean, view: '3d' | 'top', onLost: () => void) {
    this.city = new ThreeCity(el, id => this.was?.onPick('incident', id), id => this.was?.onPick('hospital', id), onLost);
    this.city.setNight(night);
    this.city.setView(view);
    this.city.look(start);
  }

  setScene(s: Scene) {
    const was = this.was;
    this.was = s;
    if (was?.hospitals !== s.hospitals) this.city.setHospitals(s.hospitals);
    if (was?.trips !== s.trips) this.city.setTrips(s.trips, id => this.was?.onPick('trip', id));
    if (was?.incidents !== s.incidents || was.selected !== s.selected) this.city.setData(s.incidents, s.selected);
    if (!was || was.traffic !== s.traffic) s.onTraffic({ state: 'nothing', at: 0 });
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
