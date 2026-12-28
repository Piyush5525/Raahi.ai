import { junction, type Incident } from '@raahi/shared';
import { useEffect, useRef } from 'react';
import { drawTile } from '../model/modelCity';

/** Which pilot sites have a camera. Replace with the backend's camera list when it exists. */
const HAS_CAMERA: Record<string, boolean> = { IFF: true, RAJ: true, SUB: true, HER: false };
/** A small drawing of the junction, always labelled as simulated. It is never presented as real footage. */
export function CameraTile({ id, incidents, night, onOpen }: { id: string; incidents: Incident[]; night: boolean; onOpen(): void }) {
  const ref = useRef<HTMLCanvasElement>(null), name = junction(id).name, data = useRef({ incidents, night });
  data.current = { incidents, night };
  const offline = incidents.some(i => i.junction === name && i.cctv === 'offline'), state = !HAS_CAMERA[id] ? 'No camera' : offline ? 'Video unavailable' : 'Simulated';
  useEffect(() => { if (state !== 'Simulated') return; const f = () => { if (ref.current && !document.hidden) drawTile(ref.current, id, data.current.incidents, data.current.night); }; f(); const t = setInterval(f, 250); return () => clearInterval(t); }, [state, id]);
  return <button className={`cam ${state === 'Simulated' ? '' : 'off'}`} onClick={onOpen} aria-label={`${name}: ${state}. Show on the map`}>{state === 'Simulated' && <canvas ref={ref} />}<span><em>{state}</em><b>{name}</b></span></button>;
}
