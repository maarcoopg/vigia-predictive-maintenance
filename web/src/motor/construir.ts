import * as THREE from 'three';
import * as P from './perfil';
import type {Modulo, P2, Zona} from './perfil';
import {corona, espiral, pala, revolucion, tapas, tornillo, tubo} from './geometria';

const G = Math.PI / 180, TAU = Math.PI * 2;
export const CENTRO = 52 * G; // dirección en la que se abre el corte: hacia la cámara y arriba
const abre = (semi: number): [number, number] => [CENTRO + semi * G, CENTRO + TAU - semi * G];
const queda = ([a, b]: [number, number]) => (f: number) => { let g = f; while (g < a) g += TAU; return g <= b; };
export const MODS: Modulo[] = ['entrada', 'fan', 'bypass', 'lpc', 'hpc', 'comb', 'hpt', 'lpt', 'tobera'];

export type Uni = {uTint: {value: THREE.Color}; uTintK: {value: number}; uHi: {value: number}; uDim: {value: number}};
export type Motor3D = {
  grupo: THREE.Group; mods: Record<Modulo, THREE.Group>; lp: THREE.Object3D[]; hp: THREE.Object3D[];
  ejeLP: THREE.Mesh; uni: Record<Zona | 'neutra', Uni>; proxies: THREE.Mesh[]; desecha: {dispose(): void}[];
};

function textura(w: number, h: number, pinta: (c: CanvasRenderingContext2D) => void, rx: number, ry: number) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  pinta(cv.getContext('2d')!);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  t.repeat.set(rx, ry);
  return t;
}

/** Levanta el turbofán completo. `fino` activa tornillería, conducciones y álabes con más detalle. */
export function construirMotor(fino: boolean, uReveal: {value: number}): Motor3D {
  const grupo = new THREE.Group(), mods = {} as Record<Modulo, THREE.Group>;
  const lp: THREE.Object3D[] = [], hp: THREE.Object3D[] = [], proxies: THREE.Mesh[] = [], desecha: {dispose(): void}[] = [];
  const uni = {} as Record<Zona | 'neutra', Uni>;
  for (const k of MODS) { const g = new THREE.Group(); mods[k] = g; grupo.add(g); }

  /** Material físico con cuatro añadidos: tinte por desviación, realce, atenuación y barrido. */
  const material = (z: Zona | 'neutra', p: THREE.MeshPhysicalMaterialParameters, gana = 1) => {
    uni[z] ??= {uTint: {value: new THREE.Color(0xf5a300)}, uTintK: {value: 0}, uHi: {value: 0}, uDim: {value: 1}};
    const u = uni[z], m = new THREE.MeshPhysicalMaterial({side: THREE.DoubleSide, ...p});
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, u, {uReveal, uGana: {value: gana}});
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying float vEx;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvEx = position.x;');
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', `#include <common>
          varying float vEx; uniform float uReveal, uTintK, uHi, uDim, uGana; uniform vec3 uTint;
          float azar(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          if (vEx > uReveal - 0.16 * azar(gl_FragCoord.xy)) discard;
          float tk = uTintK * uGana;
          float lum = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
          diffuseColor.rgb = mix(diffuseColor.rgb, uTint * (0.22 + 1.25 * lum), tk * 0.94);`)
        .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor *= 1.0 - 0.25 * tk;')
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          float fr = pow(1.0 - abs(dot(normalize(vViewPosition), normalize(normal))), 2.2);
          totalEmissiveRadiance += uTint * tk * (0.11 + 0.8 * fr);
          totalEmissiveRadiance += vec3(0.80, 0.92, 0.95) * uHi * (0.02 + 0.42 * fr);
          totalEmissiveRadiance += vec3(1.5, 1.6, 1.6) * smoothstep(0.34, 0.0, uReveal - vEx) * step(uReveal, 5.2);`)
        .replace('#include <opaque_fragment>', 'outgoingLight *= uDim;\n#include <opaque_fragment>');
    };
    m.customProgramCacheKey = () => 'vigia';
    desecha.push(m);
    return m;
  };
  const sombra = (o: THREE.Object3D) => { o.castShadow = fino; o.receiveShadow = fino; };
  const pon = (k: Modulo, ...o: THREE.Object3D[]) => { mods[k].add(...o); o.forEach(sombra); };
  const rotor = (k: Modulo, eje: THREE.Object3D[]) => {
    const g = new THREE.Group(); mods[k].add(g); eje.push(g);
    return (...o: THREE.Object3D[]) => { g.add(...o); o.forEach(sombra); };
  };
  const malla = (g: THREE.BufferGeometry, m: THREE.Material) => new THREE.Mesh(g, m);
  const seg = fino ? 96 : 56;

  // ── Superficies
  const perforado = textura(64, 64, (c) => {
    c.fillStyle = '#fff'; c.fillRect(0, 0, 64, 64); c.fillStyle = '#3a3a3a';
    for (const [x, y] of [[16, 16], [48, 48], [48, 16], [16, 48]]) { c.beginPath(); c.arc(x, y, 5.5, 0, 7); c.fill(); }
  }, 14, 14);
  const paneles = textura(512, 512, (c) => {
    c.fillStyle = '#fff'; c.fillRect(0, 0, 512, 512); c.strokeStyle = 'rgba(60,64,64,.55)'; c.lineWidth = 1.6;
    for (const x of [1, 170, 400]) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, 512); c.stroke(); }
    for (const y of [150, 330]) { c.beginPath(); c.moveTo(0, y); c.lineTo(512, y); c.stroke(); }
    c.strokeRect(210, 190, 110, 80); c.fillStyle = 'rgba(60,64,64,.6)';
    for (let i = 8; i < 512; i += 21) { c.fillRect(i, 156, 2.4, 2.4); c.fillRect(i, 336, 2.4, 2.4); c.fillRect(6, i, 2.4, 2.4); c.fillRect(176, i, 2.4, 2.4); }
  }, 0.9, 0.62);
  const cepillado = textura(8, 256, (c) => {
    for (let i = 0; i < 256; i++) { const v = 170 + Math.random() * 85; c.fillStyle = `rgb(${v},${v},${v})`; c.fillRect(0, i, 8, 1); }
  }, 1, 5);
  cepillado.colorSpace = THREE.NoColorSpace;
  desecha.push(perforado, paneles, cepillado);

  const juego = (z: Zona) => ({
    acero: material(z, {color: 0xccd1d2, metalness: 1, roughness: 0.34, vertexColors: true}),
    estator: material(z, {color: 0x7d8486, metalness: 1, roughness: 0.42, vertexColors: true}),
    tambor: material(z, {color: 0x686f71, metalness: 1, roughness: 0.5, roughnessMap: cepillado}),
    carcasa: material(z, {color: 0x737b7d, metalness: 0.95, roughness: 0.56, roughnessMap: cepillado}),
    corte: material(z, {color: 0xd3d8d2, metalness: 0, roughness: 0.62}),
    brida: material(z, {color: 0x9aa1a3, metalness: 1, roughness: 0.34}),
  });
  const pinturaP = {color: 0xc9cecb, metalness: 0.05, roughness: 0.36, clearcoat: 0.3, clearcoatRoughness: 0.4};
  const pintura = material('bypass', {...pinturaP, map: paneles}, 0.45), pinturaN = material('neutra', pinturaP);
  const labio = material('neutra', {color: 0xa4aaab, metalness: 1, roughness: 0.4});
  const acustico = material('bypass', {color: 0x5d6567, metalness: 0.4, roughness: 0.7, map: perforado});
  const corteN = material('neutra', {color: 0xd3d8d2, metalness: 0, roughness: 0.62});
  const mEje = material('neutra', {color: 0xa8aeb0, metalness: 1, roughness: 0.26});

  type Arco = [number, number];
  const carcasa = (k: Modulo, perfil: P2[], a: Arco, m: THREE.Material, c: THREE.Material) =>
    pon(k, malla(revolucion(perfil, a[0], a[1], seg), m), malla(tapas(perfil, a[0], a[1]), c));
  const bridas = (k: Modulo, x: number, r: number, a: Arco, m: THREE.Material, n: number, alto = 0.05) => {
    const pf: P2[] = [[x - 0.016, r - 0.02], [x - 0.016, r + alto], [x + 0.016, r + alto], [x + 0.016, r - 0.02]];
    pon(k, malla(revolucion(pf, a[0], a[1], seg), m), malla(tapas(pf, a[0], a[1]), m));
    if (fino) mods[k].add(corona(tornillo(x, r + alto * 0.62, 0.0105, 0.062), m, n, queda([a[0] + 0.03, a[1] - 0.03])));
  };

  // ── Góndola: toma de aire, capó del fan, álabes guía y montantes
  const aN = abre(96), aC = abre(106), aK = abre(84), by = juego('bypass');
  carcasa('entrada', P.ENTRADA, aN, pinturaN, corteN);
  const borde = P.ENTRADA.filter(([x]) => x < -2.5);
  const piel = borde.map(([x, r], i, v) => { // piel metálica pulida del labio, un pelo por fuera
    const a = v[Math.max(0, i - 1)], b = v[Math.min(v.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [x + ((b[1] - a[1]) / l) * 0.006, r - ((b[0] - a[0]) / l) * 0.006] as P2;
  });
  pon('entrada', malla(revolucion(piel, aN[0], aN[1], seg, false), labio));
  carcasa('bypass', P.CAPO_FAN, aN, pintura, by.corte);
  const forro = P.curva([[-1.9, 1.574], [-1.2, 1.583], [-0.6, 1.607], [0.1, 1.632], [0.8, 1.634]], 6);
  pon('bypass', malla(revolucion(forro, aN[0] + 0.004, aN[1] - 0.004, seg, false), acustico));
  const capoN = material('bypass', {color: 0x6a7173, metalness: 0.35, roughness: 0.62});
  carcasa('bypass', P.CAPO_NUCLEO, aC, capoN, by.corte);
  const ogv = pala({x: -0.52, rh: 0.95, rt: 1.6, cuerda: [0.2, 0.23], giro: [-0.34, -0.2], grosor: [0.1, 0.08], comba: 0.07, nEnv: 5, nPerf: fino ? 9 : 6, barrido: (s) => s * 0.16});
  pon('bypass', corona(ogv, by.acero, 44, queda(aN)));
  const montante = pala({x: 0.2, rh: 1.0, rt: 1.64, cuerda: [0.42, 0.4], giro: [0, 0], grosor: [0.13, 0.12], comba: 0, nEnv: 2, nPerf: 8, barrido: (s) => s * 0.08});
  pon('bypass', corona(montante, by.carcasa, 8, queda(aN), 0.2));
  bridas('bypass', -1.92, 1.95, aN, by.brida, 110, 0.028);

  // ── Fan: 22 álabes de material compuesto con borde de ataque metálico
  const f = juego('fan'), gf = rotor('fan', lp);
  const compuesto = material('fan', {color: 0xffffff, metalness: 0.62, roughness: 0.3, vertexColors: true, clearcoat: 0.5, clearcoatRoughness: 0.25});
  const alabe = pala({
    x: -1.5, rh: 0.43, rt: 1.558, cuerda: [0.4, 0.6, 0.5], giro: [0.3, 0.78, 1.08], grosor: [0.1, 0.034], comba: 0.075,
    nEnv: fino ? 20 : 12, nPerf: fino ? 18 : 10,
    barrido: (s) => -0.13 * Math.sin(Math.PI * Math.min(1, s * 1.05)) + 0.16 * s * s, alabeo: (s) => 0.07 * Math.sin(Math.PI * s),
    color: (u) => (u < 0.075 ? [0.74, 0.76, 0.77] : [0.062, 0.07, 0.075]),
  });
  gf(corona(alabe, compuesto, 22));
  const ojiva = material('fan', {color: 0x1b1f20, metalness: 0.3, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.12});
  gf(malla(revolucion([...P.OJIVA, [-1.7, 0.43], [-1.34, 0.475], [-1.28, 0.47], [-1.28, 0.2], [-1.4, 0.16], [-1.6, 0.16]], 0, TAU, seg, false), ojiva));
  gf(malla(espiral(P.OJIVA, 1.1, 0.045), material('neutra', {color: 0xf1f3ee, metalness: 0, roughness: 0.5, emissive: 0x333533})));
  gf(corona(tornillo(-1.72, 0.425, 0.012, 0.03), f.brida, 22));

  // ── Compresores y turbinas: trenes de rotor y estátor
  type Opc = {giro: number; tambor: P2[]; env?: number; perf?: number; comba?: number; punta?: boolean};
  const tren = (k: Zona, eje: THREE.Object3D[], et: P.Escalon[], m: ReturnType<typeof juego>, a: Arco, o: Opc) => {
    const g = rotor(k, eje);
    g(malla(revolucion(o.tambor, 0, TAU, seg), m.tambor));
    for (const e of et) {
      const n = fino ? e.n : Math.round(e.n * 0.6), c = fino ? e.c : e.c * 1.15, s = e.estator ? -1 : 1;
      const b = pala({
        x: e.x, rh: e.rh, rt: e.rt - (e.estator ? -0.012 : 0.006), cuerda: [c * 1.05, c * 0.94], giro: [o.giro * 0.62 * s, o.giro * s],
        grosor: [0.13, 0.07], comba: (o.comba ?? 0.1) * s, sombra: 1.5, nEnv: fino ? o.env ?? 3 : 2, nPerf: fino ? o.perf ?? 5 : 3,
      });
      if (e.estator) {
        pon(k, corona(b, m.estator, n, queda(a)));
        const pf: P2[] = [[e.x - c * 0.5, e.rh - 0.012], [e.x - c * 0.5, e.rh + 0.004], [e.x + c * 0.5, e.rh + 0.004], [e.x + c * 0.5, e.rh - 0.012]];
        pon(k, malla(revolucion(pf, a[0], a[1], seg), m.brida)); // anillo interior del estátor
      } else {
        g(corona(b, m.acero, n));
        if (o.punta) { // banda que une las puntas en la turbina de baja
          const pf: P2[] = [[e.x - c * 0.55, e.rt - 0.012], [e.x - c * 0.55, e.rt - 0.002], [e.x + c * 0.55, e.rt + 0.006], [e.x + c * 0.55, e.rt - 0.008]];
          g(malla(revolucion(pf, 0, TAU, seg), m.brida));
        }
      }
    }
  };
  const lpc = juego('lpc'), hpc = juego('hpc'), comb = juego('comb'), hpt = juego('hpt'), lpt = juego('lpt');
  // el calor oscurece y dora el metal de la zona caliente
  hpt.acero.color.set(0xa79a86); hpt.estator.color.set(0x80776a); hpt.tambor.color.set(0x7c756b);
  lpt.acero.color.set(0xa6a199); lpt.estator.color.set(0x77746e); lpt.carcasa.color.set(0x6d6c68);

  tren('lpc', lp, P.ETAPAS_LPC, lpc, aK, {giro: 0.78, env: 4, perf: 6, tambor: [[-1.22, 0.46], [-1.0, 0.555], [-0.5, 0.562], [-0.08, 0.528], [-0.08, 0.49], [-0.5, 0.52], [-1.0, 0.51], [-1.2, 0.42]]});
  carcasa('lpc', P.CARCASA_LPC, aK, lpc.carcasa, lpc.corte);
  bridas('lpc', -0.06, 0.71, aK, lpc.brida, 64);

  tren('hpc', hp, P.ETAPAS_HPC, hpc, aK, {giro: 0.82, env: 2, perf: 4, tambor: [[-0.02, 0.33], [0.06, 0.366], [0.6, 0.381], [1.13, 0.39], [1.16, 0.37], [1.16, 0.33], [0.6, 0.345], [0.05, 0.32]]});
  carcasa('hpc', P.CARCASA_HPC, aK, hpc.carcasa, hpc.corte);
  bridas('hpc', 0.03, 0.665, aK, hpc.brida, 64);
  bridas('hpc', 0.56, 0.57, aK, hpc.brida, 56, 0.035);
  bridas('hpc', 1.12, 0.49, aK, hpc.brida, 48);
  for (const [x, r] of [[0.18, 0.655], [0.3, 0.632], [0.42, 0.608]]) // anillos de mando de los estátores
    pon('hpc', malla(revolucion([[x - 0.012, r], [x - 0.012, r + 0.018], [x + 0.012, r + 0.018], [x + 0.012, r]], aK[0], aK[1], seg), hpc.brida));

  // ── Cámara de combustión anular: carcasa, tubo de llama perforado e inyectores
  const aL = abre(76);
  const llama = material('comb', {color: 0xa89c8b, metalness: 0.8, roughness: 0.46, map: perforado});
  carcasa('comb', P.CARCASA_COMB, aK, comb.carcasa, comb.corte);
  carcasa('comb', P.LLAMA_EXT, aL, llama, comb.corte);
  carcasa('comb', P.LLAMA_INT, aL, llama, comb.corte);
  const domo: P2[] = [[1.235, 0.425], [1.22, 0.457], [1.235, 0.49], [1.255, 0.49], [1.245, 0.457], [1.255, 0.43]];
  const interior: P2[] = [[1.15, 0.33], [1.15, 0.31], [1.7, 0.3], [1.7, 0.33]];
  pon('comb', malla(revolucion(domo, aL[0], aL[1], seg), comb.brida), malla(revolucion(interior, aL[0], aL[1], seg), comb.carcasa), malla(tapas(interior, aL[0], aL[1]), comb.corte));
  const ng = 20, dIny = queda([aK[0] - 0.12, aK[1] + 0.12]);
  const boquilla = new THREE.CylinderGeometry(0.026, 0.034, 0.075, 14); boquilla.rotateZ(Math.PI / 2); boquilla.translate(1.25, 0.457, 0);
  const vastago = tubo([[1.235, 0.46, 0], [1.2, 0.53, 0], [1.21, 0.6, 0], [1.235, 0.69, 0]], 0.0135, 14, 7);
  const tapon = new THREE.CylinderGeometry(0.03, 0.03, 0.035, 6); tapon.translate(1.235, 0.655, 0);
  pon('comb', corona(boquilla, comb.brida, ng, dIny), corona(vastago, comb.brida, ng, dIny), corona(tapon, comb.brida, ng, dIny));
  const colector = material('comb', {color: 0xb9b2a2, metalness: 1, roughness: 0.24});
  for (const [x, r, d] of [[1.235, 0.71, 0.016], [1.3, 0.705, 0.011]] as const) { // colectores de combustible
    const n = 44, pts = Array.from({length: n + 1}, (_, i) => [x, r, aK[0] - 0.1 + ((aK[1] - aK[0] + 0.2) * i) / n] as [number, number, number]);
    pon('comb', malla(tubo(pts, d, fino ? 150 : 70, 8), colector));
  }
  bridas('comb', 1.69, 0.6, aK, comb.brida, 56, 0.045);

  tren('hpt', hp, P.ETAPAS_HPT, hpt, aK, {giro: 0.95, env: 4, perf: 7, comba: 0.17, tambor: [[1.68, 0.33], [1.72, 0.39], [2.03, 0.388], [2.05, 0.35], [1.98, 0.22], [1.94, 0.2], [1.88, 0.31], [1.83, 0.2], [1.78, 0.2]]});
  carcasa('hpt', P.CARCASA_HPT, aK, hpt.carcasa, hpt.corte);
  bridas('hpt', 2.03, 0.61, aK, hpt.brida, 56, 0.045);

  tren('lpt', lp, P.ETAPAS_LPT, lpt, aK, {giro: 0.82, env: 5, perf: 6, comba: 0.14, punta: true, tambor: [[2.08, 0.37], [2.12, 0.402], [2.6, 0.426], [3.0, 0.445], [3.03, 0.42], [2.98, 0.36], [2.6, 0.375], [2.14, 0.35]]});
  carcasa('lpt', P.CARCASA_LPT, aK, lpt.carcasa, lpt.corte);
  bridas('lpt', 3.02, 0.83, aK, lpt.brida, 72);
  for (const x of [2.3, 2.55, 2.8]) { // aros perforados que refrigeran la carcasa
    const r = 0.69 + (x - 2.3) * 0.25;
    pon('lpt', malla(revolucion([[x - 0.02, r + 0.02], [x - 0.02, r + 0.045], [x + 0.02, r + 0.052], [x + 0.02, r + 0.025]], aK[0], aK[1], seg), lpt.brida));
  }

  // ── Tobera y cono de salida
  const escape = material('neutra', {color: 0x8b857b, metalness: 1, roughness: 0.46, roughnessMap: cepillado});
  carcasa('tobera', P.TOBERA, aC, escape, corteN);
  pon('tobera', malla(revolucion(P.CONO, 0, TAU, seg, false), escape));
  const salida = pala({x: 3.18, rh: 0.41, rt: 0.83, cuerda: [0.2, 0.2], giro: [0, 0], grosor: [0.14, 0.12], comba: 0, nEnv: 2, nPerf: 7});
  const escapeV = material('neutra', {color: 0x8b857b, metalness: 1, roughness: 0.4, vertexColors: true});
  pon('tobera', corona(salida, escapeV, 12, queda(aC)));

  // ── Ejes concéntricos: baja por dentro, alta por fuera
  const ejeLP = malla(revolucion([[-1.6, 0.155], [-1.3, 0.16], [-1.1, 0.105], [2.6, 0.105], [2.75, 0.17], [2.95, 0.36], [2.98, 0.36], [2.98, 0.07], [-1.6, 0.07]], 0, TAU, 48), mEje);
  sombra(ejeLP);
  const gl = new THREE.Group(); gl.add(ejeLP); grupo.add(gl); lp.push(gl);
  rotor('lpc', lp)(malla(revolucion([[-0.95, 0.5], [-0.72, 0.16], [-0.7, 0.11], [-0.76, 0.11], [-1.0, 0.49]], 0, TAU, 64), lpc.tambor));
  rotor('hpc', hp)(
    malla(revolucion([[-0.02, 0.34], [0.12, 0.17], [1.16, 0.17], [1.72, 0.2], [1.82, 0.22], [1.82, 0.19], [1.16, 0.135], [0.05, 0.135], [-0.06, 0.31]], 0, TAU, 64), mEje),
    corona(tornillo(1.17, 0.185, 0.013, 0.05), hpc.brida, 24));

  // ── Conducciones sobre las carcasas, junto a los dos bordes del corte
  if (fino) {
    const t = material('neutra', {color: 0xb4b5ae, metalness: 1, roughness: 0.25}), b = aK[0], c = aK[1];
    const va = (k: Modulo, r: number, ...p: [number, number, number][]) => pon(k, malla(tubo(p, r, 60, 10), t));
    va('hpc', 0.03, [0.5, 0.58, b + 0.12], [0.56, 0.69, b + 0.14], [0.8, 0.7, b + 0.2], [1.06, 0.66, b + 0.2], [1.1, 0.5, b + 0.22]);
    va('hpc', 0.014, [0.1, 0.7, b + 0.1], [0.4, 0.69, b + 0.32], [0.9, 0.62, b + 0.36], [1.12, 0.56, b + 0.34]);
    va('lpt', 0.026, [2.12, 0.66, b + 0.1], [2.14, 0.77, b + 0.12], [2.5, 0.84, b + 0.2], [2.9, 0.92, b + 0.16], [2.96, 0.82, b + 0.14]);
    va('hpc', 0.018, [0.08, 0.72, c - 0.1], [0.5, 0.67, c - 0.16], [0.9, 0.62, c - 0.1], [1.12, 0.62, c - 0.12]);
    va('lpt', 0.018, [2.1, 0.7, c - 0.12], [2.5, 0.82, c - 0.18], [2.96, 0.9, c - 0.12]);
  }

  // ── Volúmenes invisibles para el puntero
  const invisible = new THREE.MeshBasicMaterial({side: THREE.DoubleSide});
  desecha.push(invisible);
  const vol: [Zona, P2[], boolean][] = [
    ['fan', [[-2.27, 0], [-1.75, 0.45], [-1.75, 1.56], [-1.3, 1.56], [-1.25, 0.4]], false],
    ['lpc', [[-1.15, 0.5], [-1.0, 0.83], [-0.02, 0.72], [-0.02, 0.4]], false],
    ['hpc', [[0, 0.3], [0, 0.69], [1.14, 0.52], [1.14, 0.3]], false],
    ['comb', [[1.16, 0.3], [1.18, 0.6], [1.35, 0.7], [1.69, 0.63], [1.69, 0.3]], false],
    ['hpt', [[1.7, 0.3], [1.7, 0.62], [2.04, 0.63], [2.04, 0.3]], false],
    ['lpt', [[2.06, 0.3], [2.06, 0.64], [3.04, 0.86], [3.04, 0.3]], false],
    ['bypass', P.CAPO_FAN, true], ['bypass', P.CAPO_NUCLEO, true],
  ];
  for (const [z, p, parcial] of vol) {
    const m = new THREE.Mesh(parcial ? revolucion(p, aN[0], aN[1], 24) : revolucion(p, 0, TAU, 24, false), invisible);
    m.visible = false; m.userData = {zona: z, auxiliar: true};
    mods[z].add(m); proxies.push(m);
  }
  return {grupo, mods, lp, hp, ejeLP, uni, proxies, desecha};
}
