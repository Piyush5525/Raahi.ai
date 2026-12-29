import type { LngLat } from '@raahi/shared';
import * as THREE from 'three';

/** Places and lines of the 3D city. 1 unit = 100 m, +x east, +z south. */
export type P2 = [number, number];
export const flat = (p: LngLat): P2 => [(p[0] - 77.06) * 978, -(p[1] - 28.45) * 1110];
export const round = (x: number, z: number): LngLat => [77.06 + x / 978, 28.45 - z / 1110];
export const gap = (a: P2, b: P2) => Math.hypot(b[0] - a[0], b[1] - a[1]);
export const lengthOf = (l: P2[]) => l.reduce((s, p, i) => (i ? s + gap(l[i - 1], p) : 0), 0);

/** The part of a line between two distances along it. */
export function cut(l: P2[], from: number, to: number): P2[] {
  const out: P2[] = [];
  let run = 0;
  for (let i = 1; i < l.length; i++) {
    const a = l[i - 1], b = l[i], d = gap(a, b) || 1e-6, at = (t: number): P2 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    if (run + d >= from && run <= to) {
      if (!out.length) out.push(at(Math.max(0, (from - run) / d)));
      out.push(at(Math.min(1, (to - run) / d)));
    }
    run += d;
  }
  return out.filter((p, i) => !i || gap(p, out[i - 1]) > 1e-3);
}

/** The place on the line that is nearest to `p`: how far along it, and how far away. */
export function nearest(l: P2[], p: P2): { along: number; off: number } {
  let off = Infinity, along = 0, run = 0;
  for (let i = 1; i < l.length; i++) {
    const a = l[i - 1], b = l[i], dx = b[0] - a[0], dz = b[1] - a[1], q = Math.hypot(dx, dz) || 1e-6;
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (q * q))), d = Math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dz * t);
    if (d < off) { off = d; along = run + q * t; }
    run += q;
  }
  return { along, off };
}

/** A flat strip along a line, with round ends. The texture coordinate runs along its length, in units. */
export function ribbon(l: P2[], w: number, y: number) {
  const p: number[] = [], id: number[] = [], uv: number[] = [], n = l.length;
  let run = 0;
  for (let i = 0; i < n; i++) {
    if (i) run += gap(l[i - 1], l[i]);
    const a = l[Math.max(0, i - 1)], b = l[Math.min(n - 1, i + 1)], dx = b[0] - a[0], dz = b[1] - a[1], q = Math.hypot(dx, dz) || 1;
    p.push(l[i][0] - (dz / q) * w, y, l[i][1] + (dx / q) * w, l[i][0] + (dz / q) * w, y, l[i][1] - (dx / q) * w);
    uv.push(run, 0, run, 1);
    if (i) { const o = i * 2; id.push(o - 2, o, o - 1, o - 1, o, o + 1); }
  }
  for (const e of [l[0], l[n - 1]]) {
    const o = p.length / 3;
    p.push(e[0], y, e[1]); uv.push(0, 0);
    for (let k = 0; k <= 14; k++) { const a = (k / 14) * Math.PI * 2; p.push(e[0] + Math.cos(a) * w, y, e[1] + Math.sin(a) * w); uv.push(0, 0); if (k) id.push(o, o + k + 1, o + k); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(p.map((_, i) => (i % 3 === 1 ? 1 : 0)), 3));
  g.setIndex(id);
  return g;
}

/** Takes an object out of the scene and gives its memory back. What is marked `shared` belongs to others. */
export function wipe(g: THREE.Object3D) {
  g.traverse(o => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || m.userData.shared) return;
    m.geometry.dispose();
    (Array.isArray(m.material) ? m.material : [m.material]).forEach(x => x.dispose());
  });
  g.removeFromParent();
}

export function strip(g: THREE.Group, l: P2[], w: number, y: number, c: string, opacity: number, order: number, map?: THREE.Texture) {
  if (l.length < 2) return;
  const m = new THREE.Mesh(ribbon(l, w, y), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity, depthWrite: false, fog: false, map: map ?? null }));
  m.renderOrder = order;
  g.add(m);
}
