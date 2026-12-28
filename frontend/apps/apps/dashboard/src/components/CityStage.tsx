import { useEffect, useRef } from 'react';
import { ModelCity } from '../model/modelCity';

/** The built-in 3D model behind the sign-in card. It needs no key and no network. */
export function CityStage() {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { const e = new ModelCity(box.current!, () => {}, true); e.setNight(false); e.setData([], ''); e.setView('3d'); return () => e.destroy(); }, []);
  return <div ref={box} className="stage" />;
}
