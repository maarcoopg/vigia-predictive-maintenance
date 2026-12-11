import * as THREE from 'three';
import {toCreasedNormals} from 'three/addons/utils/BufferGeometryUtils.js';
import type {P2} from './perfil';

/** Posición a partir de eje, radio y ángulo. φ = 0 mira hacia arriba y crece hacia la cámara. */
const punto = (x: number, r: number, f: number): [number, number, number] => [x, r * Math.cos(f), r * Math.sin(f)];

function construir(pos: number[], idx: number[], col?: number[], uv?: number[]) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  if (col) g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  if (uv) g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

/** Sólido de revolución alrededor de X. Con `cerrado`, el perfil es un polígono macizo. */
export function revolucion(perfil: P2[], f0 = 0, f1 = Math.PI * 2, seg = 96, cerrado = true) {
  const p = cerrado ? [...perfil, perfil[0]] : perfil, m = p.length;
  const pos: number[] = [], idx: number[] = [], uv: number[] = [];
  let largo = 0;
  const ac = p.map((q, i) => (largo += i ? Math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) : 0));
  for (let j = 0; j <= seg; j++) {
    const f = f0 + ((f1 - f0) * j) / seg;
    for (let i = 0; i < m; i++) { pos.push(...punto(p[i][0], p[i][1], f)); uv.push(((f1 - f0) * j) / seg, ac[i]); }
  }
  for (let j = 0; j < seg; j++) for (let i = 0; i < m - 1; i++) {
    const a = j * m + i, b = a + 1, c = a + m, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  const g = construir(pos, idx, undefined, uv);
  const s = toCreasedNormals(g, 0.6);
  g.dispose();
  return s;
}

/** Caras del corte: el perfil relleno en los dos ángulos donde se ha seccionado la pieza. */
export function tapas(perfil: P2[], f0: number, f1: number) {
  const v = perfil.map(([x, y]) => new THREE.Vector2(x, y));
  const tri = THREE.ShapeUtils.triangulateShape(v, []);
  const pos: number[] = [], idx: number[] = [];
  [f0, f1].forEach((f, k) => {
    const b = pos.length / 3;
    perfil.forEach(([x, r]) => pos.push(...punto(x, r, f)));
    tri.forEach(([a, c, d]) => (k ? idx.push(b + a, b + c, b + d) : idx.push(b + a, b + d, b + c)));
  });
  const g = construir(pos, idx);
  g.computeVertexNormals();
  return g;
}

export type Pala = {
  x: number; rh: number; rt: number;
  cuerda: P2 | [number, number, number]; giro: P2 | [number, number, number];
  grosor?: P2; comba?: number; barrido?: (s: number) => number; alabeo?: (s: number) => number;
  nEnv?: number; nPerf?: number; color?: (u: number, s: number) => [number, number, number];
  /** Rapidez con la que la raíz, en sombra, aclara hacia la punta. */
  sombra?: number;
};
const tres = (v: number[], s: number) => (v.length === 2 ? v[0] + (v[1] - v[0]) * s
  : (1 - s) * (1 - 2 * s) * v[0] + 4 * s * (1 - s) * v[1] + s * (2 * s - 1) * v[2]);

/** Álabe con perfil aerodinámico, torsión, comba y barrido, enrollado sobre el cilindro. */
export function pala(o: Pala) {
  const nE = o.nEnv ?? 3, nP = o.nPerf ?? 6, g = o.grosor ?? [0.11, 0.05], comba = o.comba ?? 0.08;
  const vuelta = nP * 2, pos: number[] = [], col: number[] = [], idx: number[] = [];
  for (let e = 0; e <= nE; e++) {
    const s = e / nE, r = o.rh + (o.rt - o.rh) * s, c = tres(o.cuerda, s), a = tres(o.giro, s);
    const ca = Math.cos(a), sa = Math.sin(a), gr = g[0] + (g[1] - g[0]) * s;
    for (let k = 0; k < vuelta; k++) {
      const cara = k <= nP ? 1 : -1, q = k <= nP ? k / nP : 2 - k / nP;
      const u = 0.5 * (1 - Math.cos(Math.PI * q)); // más puntos en los bordes
      const t = 5 * gr * (0.2969 * Math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1036 * u ** 4);
      const n = (4 * comba * u * (1 - u) * (1 - 0.6 * s) + cara * t) * c, m = (u - 0.5) * c;
      const x = o.x + m * ca - n * sa + (o.barrido?.(s) ?? 0), z = m * sa + n * ca + (o.alabeo?.(s) ?? 0);
      pos.push(...punto(x, r, z / r));
      const oclusion = 0.3 + 0.7 * Math.min(1, s * (o.sombra ?? 2.4)) ** 1.5;
      const [R, G, B] = o.color?.(u, s) ?? [1, 1, 1];
      col.push(R * oclusion, G * oclusion, B * oclusion);
    }
  }
  for (let e = 0; e < nE; e++) for (let k = 0; k < vuelta; k++) {
    const a = e * vuelta + k, b = e * vuelta + ((k + 1) % vuelta), c = a + vuelta, d = b + vuelta;
    idx.push(a, c, b, b, c, d);
  }
  for (let k = 1; k < vuelta - 1; k++) idx.push(nE * vuelta, nE * vuelta + k + 1, nE * vuelta + k);
  const geo = construir(pos, idx, col);
  geo.computeVertexNormals();
  return geo;
}

/** Corona de piezas iguales repartidas por ángulo; `dentro` descarta las que caen en el corte. */
export function corona(g: THREE.BufferGeometry, m: THREE.Material, n: number, dentro?: (f: number) => boolean, desfase = 0) {
  const ang: number[] = [];
  for (let i = 0; i < n; i++) { const f = desfase + (i / n) * Math.PI * 2; if (!dentro || dentro(f)) ang.push(f); }
  const malla = new THREE.InstancedMesh(g, m, ang.length), mat = new THREE.Matrix4();
  ang.forEach((f, i) => malla.setMatrixAt(i, mat.makeRotationX(f)));
  malla.frustumCulled = false;
  return malla;
}

/** Tubería que sigue una lista de puntos [x, radio, ángulo]. */
export function tubo(pts: [number, number, number][], r: number, seg = 40, lados = 8) {
  const c = new THREE.CatmullRomCurve3(pts.map(([x, R, f]) => new THREE.Vector3(...punto(x, R, f))));
  return new THREE.TubeGeometry(c, seg, r, lados);
}

/** Tornillo de brida: prisma hexagonal tumbado sobre el eje, ya colocado en su radio. */
export function tornillo(x: number, r: number, d = 0.011, largo = 0.03) {
  const g = new THREE.CylinderGeometry(d, d, largo, 6);
  g.rotateZ(Math.PI / 2);
  g.translate(x, r, 0);
  return g;
}

/** Espiral pintada en la ojiva, como la que llevan los motores para que se vea si giran. */
export function espiral(perfil: P2[], vueltas: number, ancho: number) {
  const pos: number[] = [], idx: number[] = [], n = 90;
  for (let i = 0; i <= n; i++) {
    const t = i / n, q = (0.16 + 0.74 * t) * (perfil.length - 1), k = Math.min(perfil.length - 2, Math.floor(q)), w = q - k;
    const x = perfil[k][0] + (perfil[k + 1][0] - perfil[k][0]) * w, r = perfil[k][1] + (perfil[k + 1][1] - perfil[k][1]) * w;
    const f = t * vueltas * Math.PI * 2, a = (ancho * Math.sin(Math.PI * Math.min(1, 0.12 + t * 0.88))) / Math.max(r, 0.06);
    pos.push(...punto(x - 0.006, r + 0.005, f - a), ...punto(x - 0.006, r + 0.005, f + a));
    if (i < n) { const b = i * 2; idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); }
  }
  const g = construir(pos, idx);
  g.computeVertexNormals();
  return g;
}

/** Reparte `n` puntos por la superficie de todas las mallas, en proporción a su área. */
export function muestrear(raiz: THREE.Object3D, n: number) {
  const lista: {g: THREE.BufferGeometry; mats: THREE.Matrix4[]; ac: Float32Array; peso: number}[] = [];
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  raiz.updateMatrixWorld(true);
  raiz.traverse((o) => {
    const m = o as THREE.InstancedMesh;
    if (!(o as THREE.Mesh).isMesh || o.userData.auxiliar) return;
    const g = m.geometry, p = g.attributes.position, ix = g.index, nt = (ix ? ix.count : p.count) / 3;
    const ac = new Float32Array(nt);
    let s = 0;
    for (let t = 0; t < nt; t++) {
      const [i, j, k] = [0, 1, 2].map((q) => (ix ? ix.getX(t * 3 + q) : t * 3 + q));
      a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, j); c.fromBufferAttribute(p, k);
      s += b.sub(a).cross(c.sub(a)).length() / 2;
      ac[t] = s;
    }
    const mats: THREE.Matrix4[] = [];
    if (m.isInstancedMesh) for (let i = 0; i < m.count; i++) { const q = new THREE.Matrix4(); m.getMatrixAt(i, q); mats.push(q.premultiply(o.matrixWorld)); }
    else mats.push(o.matrixWorld.clone());
    // la raíz del área da más presencia a las piezas pequeñas del núcleo
    lista.push({g, mats, ac, peso: Math.pow(s * mats.length, 0.72)});
  });
  const total = lista.reduce((s, l) => s + l.peso, 0), out = new Float32Array(n * 3);
  let w = 0;
  for (const l of lista) {
    const hasta = Math.min(n, Math.round(w + (l.peso / total) * n)), p = l.g.attributes.position, ix = l.g.index, max = l.ac[l.ac.length - 1];
    for (let i = Math.round(w); i < hasta; i++) {
      const q = Math.random() * max;
      let lo = 0, hi = l.ac.length - 1;
      while (lo < hi) { const mid = (lo + hi) >> 1; if (l.ac[mid] < q) lo = mid + 1; else hi = mid; }
      const id = (k: number) => (ix ? ix.getX(lo * 3 + k) : lo * 3 + k);
      a.fromBufferAttribute(p, id(0)); b.fromBufferAttribute(p, id(1)).sub(a); c.fromBufferAttribute(p, id(2)).sub(a);
      let u = Math.random(), v = Math.random();
      if (u + v > 1) { u = 1 - u; v = 1 - v; }
      a.addScaledVector(b, u).addScaledVector(c, v).applyMatrix4(l.mats[(Math.random() * l.mats.length) | 0]);
      out.set([a.x, a.y, a.z], i * 3);
    }
    w += (l.peso / total) * n;
  }
  return out;
}

