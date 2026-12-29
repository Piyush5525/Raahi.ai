import type { MovingAmbulance } from '@raahi/shared';
import { usePoll } from '../components/ui';
import { server } from '../config';

/** Ambulances with a job, for the people who watch the roads: where they are and where they go, and nothing about a patient. The demonstration server has practice drives instead. */
export function useMoving(demo: boolean | undefined) {
  const ask = async (): Promise<MovingAmbulance[] | null> => {
    if (demo === undefined) return null;
    if (!demo) return server.movingAmbulances();
    return (await server.guidedTrips()).map(t => ({
      ambulance: `Practice, ${t.driver}`, to: 'practice', place: '', eta: null, coords: t.coords, reports: [],
      position: t.position && { ...t.position, age_s: t.age_s ?? 0, stale: !t.gps_ok },
    }));
  };
  const { data, error } = usePoll(ask, 10000, [demo]);
  return { moving: data, error };
}
