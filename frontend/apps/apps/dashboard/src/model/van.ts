import type { LngLat } from '@raahi/shared';
import { bearing, lineLength, locateOnLine, pointAt } from '@raahi/shared';

/** Pictures of the 3D ambulance from 24 sides, for the maps that cannot hold the model itself. */
const SIDES = 24, SIZE = 176;
export interface VanPicture { url: string; data: ImageData }
let pictures: VanPicture[] | null = null, making: Promise<void> | null = null;
export const vanReady = () => !!pictures;
/** heading: degrees from the top of the screen. */
export const sideOf = (heading: number) => ((Math.round((heading / 360) * SIDES) % SIDES) + SIDES) % SIDES;
export const vanAt = (heading: number) => pictures?.[sideOf(heading)] ?? null;
export const vanPictures = () => pictures ?? [];

/** Draws them once. Without WebGL the maps keep their plain sign. */
export function prepareVan(): Promise<void> {
  return (making ??= (async () => {
    const [THREE, { ambulance }, { RoomEnvironment }] = await Promise.all([import('three'), import('./ambulance'), import('three/examples/jsm/environments/RoomEnvironment.js')]);
    const logo = new Image();
    logo.src = './logo.svg';
    await logo.decode().catch(() => {});
    await document.fonts.load('700 40px "Jost Variable"').catch(() => {});
    const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }), scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(24, 1, 1, 60);
    try {
      r.setSize(SIZE, SIZE, false); r.setClearColor(0, 0); r.toneMapping = THREE.NoToneMapping;
      const pm = new THREE.PMREMGenerator(r);
      scene.environment = pm.fromScene(new RoomEnvironment(), 0.03).texture; scene.environmentIntensity = 0.5;
      const sun = new THREE.DirectionalLight('#fff4e6', 1.7), van = ambulance(logo) as import('three').Group;
      sun.position.set(-6, 10, 5);
      scene.add(new THREE.HemisphereLight('#ffffff', '#cfd4fa', 2.1), sun, van);
      cam.position.set(0, 11.6, 11.4); cam.lookAt(0, 1.1, 0);
      const c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true })!, out: VanPicture[] = [];
      c.width = c.height = SIZE;
      for (let k = 0; k < SIDES; k++) {
        // the nose of the model points to +x; a heading of 0 goes up the screen, which is -z
        van.rotation.y = Math.PI / 2 - (k / SIDES) * Math.PI * 2;
        r.render(scene, cam);
        g.clearRect(0, 0, SIZE, SIZE);
        g.fillStyle = '#1d214733'; g.beginPath(); g.ellipse(SIZE / 2, SIZE * 0.56, SIZE * 0.36, SIZE * 0.27, 0, 0, 7); g.fill();
        g.drawImage(r.domElement, 0, 0);
        out.push({ url: c.toDataURL('image/png'), data: g.getImageData(0, 0, SIZE, SIZE) });
      }
      pictures = out;
    } finally { r.dispose(); r.forceContextLoss(); }
  })().catch(() => {}));
}

/** Which way the vehicle looks: along its line, or as its phone says. */
export function headingOn(line: LngLat[] | undefined, at: LngLat, own?: number): number {
  if (own !== undefined) return own;
  if (!line || line.length < 2) return 90;
  const whole = lineLength(line), km = Math.min(locateOnLine(line, at).km, whole - 0.03), a = pointAt(line, Math.max(0, km)), b = pointAt(line, Math.min(whole, Math.max(0, km) + 0.03));
  return bearing(a, b);
}
