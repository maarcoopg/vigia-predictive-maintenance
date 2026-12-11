import * as THREE from 'three';
import type {P2} from './perfil';
import {muestrear} from './geometria';

const TAU = Math.PI * 2;
const ADITIVO = {transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false} as const;

export type UPolvo = {uForma: {value: number}; uEsc: {value: number}; uSuelto: {value: number}; uAlfa: {value: number}};

/** Nube que se ordena hasta dibujar el motor, de la toma de aire a la tobera. */
export function crearPolvo(motor: THREE.Object3D, n: number, u: UPolvo, uReveal: {value: number}, uT: {value: number}) {
  const forma = muestrear(motor, n), nube = new Float32Array(n * 3), az = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.random() * TAU, r = 1.2 + Math.pow(Math.random(), 0.6) * 4.2;
    nube.set([-9 + Math.random() * 19, r * Math.cos(a), r * Math.sin(a)], i * 3);
    az[i] = Math.random();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(forma, 3));
  g.setAttribute('aNube', new THREE.BufferAttribute(nube, 3));
  g.setAttribute('aAzar', new THREE.BufferAttribute(az, 1));
  const p = new THREE.Points(g, new THREE.ShaderMaterial({
    ...ADITIVO, uniforms: {...u, uReveal, uT},
    vertexShader: `attribute vec3 aNube; attribute float aAzar; uniform float uForma, uT, uReveal, uEsc, uSuelto; varying float vA;
      void main(){
        float ret = clamp((position.x + 2.8) / 7.0, 0.0, 1.0) * 0.45 + aAzar * 0.15;
        float t = clamp((uForma - ret) / 0.4, 0.0, 1.0); float e = 1.0 - pow(1.0 - t, 3.0);
        vec3 p = mix(aNube, position, e);
        float a = (1.0 - e) * (2.2 + aAzar * 2.4) + uSuelto * (0.5 + aAzar); float c = cos(a), s = sin(a);
        p.yz = mat2(c, -s, s, c) * p.yz;
        p.yz *= 1.0 + uSuelto * (0.25 + aAzar * 0.6); p.x += uSuelto * (aAzar - 0.5) * 1.4;
        p += (1.0 - e) * 0.12 * vec3(sin(uT + aAzar * 40.0), cos(uT * 0.8 + aAzar * 31.0), sin(uT * 0.7 + aAzar * 22.0));
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = max(1.0, (0.016 + 0.016 * aAzar) * uEsc / -mv.z);
        vA = step(uReveal - 0.1, position.x) * (0.22 + 0.5 * e);
      }`,
    fragmentShader: `uniform float uAlfa; varying float vA; void main(){
      float d = length(gl_PointCoord - 0.5); float a = smoothstep(0.5, 0.05, d);
      gl_FragColor = vec4(vec3(0.80, 0.88, 0.89) * a * vA * uAlfa, 1.0); }`,
  }));
  p.frustumCulled = false;
  return p;
}

// Las dos corrientes: [x, radio mínimo, radio máximo, brillo]
const NUCLEO = [[-4.6, 0.42, 1.0, 0], [-3, 0.46, 0.92, 0.5], [-2.2, 0.48, 0.86, 0.6], [-1.3, 0.56, 0.84, 0.6], [-0.9, 0.6, 0.78, 0.7], [-0.1, 0.55, 0.64, 0.7], [0.1, 0.42, 0.58, 0.7], [1.1, 0.4, 0.44, 0.8], [1.28, 0.4, 0.52, 1.6], [1.5, 0.39, 0.52, 2.4], [1.7, 0.41, 0.49, 2.2], [2.05, 0.42, 0.54, 1.7], [2.5, 0.45, 0.65, 1.3], [3.0, 0.48, 0.76, 1.1], [3.7, 0.36, 0.64, 0.9], [4.6, 0.08, 0.6, 0.5], [7.4, 0.04, 0.74, 0]];
const FUERA = [[-4.6, 0.95, 2.0, 0], [-3, 0.9, 1.62, 0.35], [-2.3, 0.88, 1.5, 0.45], [-1.5, 0.86, 1.5, 0.45], [-0.8, 0.98, 1.55, 0.45], [0, 1.05, 1.56, 0.45], [0.86, 1.08, 1.58, 0.45], [2, 1.05, 1.56, 0.36], [3.6, 0.95, 1.55, 0.25], [7.4, 0.9, 1.6, 0]];
const SEP: P2[] = [[-2.4, -1.75], [-1.5, -1.15], [-0.55, -0.55], [0.5, 0], [1.4, 0.6], [1.87, 1.15], [2.55, 1.7], [3.5, 2.45]];
const separa = (x: number) => { // cuánto se aparta el módulo que hay en esa cota
  if (x <= SEP[0][0]) return SEP[0][1];
  for (let i = 0; i < SEP.length - 1; i++) if (x <= SEP[i + 1][0]) return SEP[i][1] + ((SEP[i + 1][1] - SEP[i][1]) * (x - SEP[i][0])) / (SEP[i + 1][0] - SEP[i][0]);
  return 2.45;
};

/** Aire que entra por el fan: una parte cruza el núcleo y el resto lo rodea. */
export function crearFlujo(n: number, uAlfa: {value: number}, uT: {value: number}, uExp: {value: number}) {
  const W = 128, data = new Float32Array(W * 4 * 4);
  [NUCLEO, FUERA].forEach((l, fila) => {
    for (let i = 0; i < W; i++) {
      const x = l[0][0] + ((l[l.length - 1][0] - l[0][0]) * i) / (W - 1);
      let k = 0; while (k < l.length - 2 && l[k + 1][0] < x) k++;
      const t = (x - l[k][0]) / (l[k + 1][0] - l[k][0]), q = [1, 2, 3].map((c) => l[k][c] + (l[k + 1][c] - l[k][c]) * t);
      data.set([x, q[0], q[1], q[2]], (fila * 2 * W + i) * 4);
      data.set([separa(x), 0, 0, 0], ((fila * 2 + 1) * W + i) * 4);
    }
  });
  const tex = new THREE.DataTexture(data, W, 4, THREE.RGBAFormat, THREE.FloatType);
  tex.needsUpdate = true;
  const s = new Float32Array(n * 8), cola = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) {
    const v = [Math.random(), Math.random(), Math.random(), i < n * 0.52 ? 0 : 1];
    s.set(v, i * 8); s.set(v, i * 8 + 4); cola[i * 2 + 1] = 1;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 6), 3));
  g.setAttribute('aS', new THREE.BufferAttribute(s, 4));
  g.setAttribute('aCola', new THREE.BufferAttribute(cola, 1));
  const o = new THREE.LineSegments(g, new THREE.ShaderMaterial({
    ...ADITIVO, uniforms: {uAlfa, uT, uExp, uRuta: {value: tex}},
    vertexShader: `attribute vec4 aS; attribute float aCola; uniform sampler2D uRuta; uniform float uT, uExp; varying float vA; varying float vC;
      vec4 lee(float t, float fila){ return texture2D(uRuta, vec2(t * (127.0 / 128.0) + 0.5 / 128.0, (fila + 0.5) / 4.0)); }
      void main(){
        bool nuc = aS.w < 0.5;
        float t = fract(aS.x + uT * (nuc ? 0.115 : 0.15) * (0.85 + 0.3 * aS.z)) - aCola * (nuc ? 0.016 : 0.026);
        t = clamp(t, 0.0, 1.0);
        vec4 q = lee(t, aS.w * 2.0); float ex = lee(t, aS.w * 2.0 + 1.0).x;
        float r = mix(q.y, q.z, sqrt(aS.z));
        float giro = smoothstep(-1.6, -0.9, q.x) * 0.5 + (nuc ? smoothstep(-0.9, 3.0, q.x) * 1.1 : 0.0);
        float f = aS.y * 6.2832 + giro;
        vA = q.w * (1.0 - aCola) * (nuc ? 0.5 : 0.24); vC = clamp(q.w - 1.0, 0.0, 1.0);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(q.x + ex * uExp, r * cos(f), r * sin(f), 1.0);
      }`,
    fragmentShader: `uniform float uAlfa; varying float vA; varying float vC; void main(){
      gl_FragColor = vec4(mix(vec3(0.62, 0.78, 0.82), vec3(1.0, 0.93, 0.84), vC) * vA * uAlfa, 1.0); }`,
  }));
  o.frustumCulled = false;
  return {o, tex};
}

/** Combustión a la salida de cada inyector. Es blanca para no confundirla con una alarma. */
export function crearLlamas(uAlfa: {value: number}, uT: {value: number}, uEsc: {value: number}) {
  const n = 140, pos = new Float32Array(n * 3), al = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) {
    const f = ((i % 20) / 20) * TAU, t = Math.floor(i / 20) / 6, r = 0.457 + Math.sin(i * 7.1) * 0.02 * t;
    pos.set([1.3 + t * 0.3, r * Math.cos(f), r * Math.sin(f)], i * 3); al.set([t, Math.random()], i * 2);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aL', new THREE.BufferAttribute(al, 2));
  const o = new THREE.Points(g, new THREE.ShaderMaterial({
    ...ADITIVO, uniforms: {uT, uEsc, uAlfa},
    vertexShader: `attribute vec2 aL; uniform float uT, uEsc; varying float vA; varying float vT;
      void main(){ vT = aL.x; vA = (1.0 - aL.x * 0.75) * (0.72 + 0.28 * sin(uT * 17.0 + aL.y * 60.0));
        vec3 p = position; p.x += 0.012 * sin(uT * 23.0 + aL.y * 40.0);
        vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv; gl_PointSize = (0.1 + 0.09 * aL.x) * uEsc / -mv.z; }`,
    fragmentShader: `uniform float uAlfa; varying float vA; varying float vT; void main(){
      float d = length(gl_PointCoord - 0.5) * 2.0, a = max(0.0, exp(-d * d * 5.0) - 0.0067);
      gl_FragColor = vec4(mix(vec3(0.75, 0.88, 1.0), vec3(1.0, 0.86, 0.7), vT) * a * vA * uAlfa * 0.75, 1.0); }`,
  }));
  o.frustumCulled = false;
  return o;
}
