/**
 * Medidas del turbofán, en unidades de radio de fan ≈ 1,56. El eje del motor es X y el aire
 * entra por X negativo. Las comparten el modelo 3D y el dibujo en sección (SVG), de modo que
 * los dos enseñan el mismo motor: dos ejes, alta derivación, escalones 1 + 3 | 9 | 2 | 5.
 */
export type Zona = 'fan' | 'bypass' | 'lpc' | 'hpc' | 'comb' | 'hpt' | 'lpt';
export type Modulo = Zona | 'entrada' | 'tobera';
export type P2 = [number, number];

export const ZONAS: Zona[] = ['fan', 'bypass', 'lpc', 'hpc', 'comb', 'hpt', 'lpt'];

export const NOMBRE: Record<Zona, {largo: string; corto: string; sigla: string}> = {
  fan: {largo: 'Fan', corto: 'Fan', sigla: 'FAN'},
  bypass: {largo: 'Conducto de derivación', corto: 'Derivación', sigla: 'BYP'},
  lpc: {largo: 'Compresor de baja presión', corto: 'Compresor baja', sigla: 'LPC'},
  hpc: {largo: 'Compresor de alta presión', corto: 'Compresor alta', sigla: 'HPC'},
  comb: {largo: 'Cámara de combustión', corto: 'Combustión', sigla: 'CC'},
  hpt: {largo: 'Turbina de alta presión', corto: 'Turbina alta', sigla: 'HPT'},
  lpt: {largo: 'Turbina de baja presión', corto: 'Turbina baja', sigla: 'LPT'},
};

/** Punto al que apunta el rótulo de cada zona: [x, radio]. */
export const ANCLA: Record<Zona, P2> = {
  fan: [-1.5, 1.25], bypass: [-1.0, 1.75], lpc: [-0.72, 0.76], hpc: [0.5, 0.5],
  comb: [1.4, 0.56], hpt: [1.86, 0.52], lpt: [2.5, 0.72],
};

/** Separación de cada módulo en la vista explosionada. La derivación se retira hacia atrás. */
export const SEPARA: Record<Modulo, [number, number, number]> = {
  entrada: [-1.75, 0, 0], fan: [-1.15, 0, 0], bypass: [0.1, -1.5, -1.9], lpc: [-0.55, 0, 0],
  hpc: [0, 0, 0], comb: [0.6, 0, 0], hpt: [1.15, 0, 0], lpt: [1.7, 0, 0], tobera: [2.45, 0, 0],
};

/** Catmull-Rom sobre una lista de puntos: da perfiles continuos a partir de pocas cotas. */
export function curva(p: P2[], n = 8): P2[] {
  const out: P2[] = [];
  for (let i = 0; i < p.length - 1; i++) {
    const a = p[Math.max(0, i - 1)], b = p[i], c = p[i + 1], d = p[Math.min(p.length - 1, i + 2)];
    for (let k = 0; k < n; k++) {
      const t = k / n, t2 = t * t, t3 = t2 * t;
      const f = (j: 0 | 1) => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2 + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t3);
      out.push([f(0), f(1)]);
    }
  }
  out.push(p[p.length - 1]);
  return out;
}

// ── Carcasas: perfiles cerrados (exterior de ida, interior de vuelta)
export const ENTRADA: P2[] = [
  ...curva([[-1.96, 1.935], [-2.25, 1.9], [-2.52, 1.83], [-2.68, 1.74], [-2.735, 1.655], [-2.68, 1.585], [-2.5, 1.548], [-2.25, 1.552], [-1.96, 1.578]], 7),
];
export const CAPO_FAN: P2[] = [
  ...curva([[-1.94, 1.936], [-1.4, 1.95], [-0.7, 1.93], [0.1, 1.83], [0.86, 1.66]], 8),
  ...curva([[0.86, 1.64], [0.1, 1.64], [-0.6, 1.615], [-1.2, 1.59], [-1.94, 1.58]], 8),
];
export const CAPO_NUCLEO: P2[] = [
  ...curva([[-1.0, 0.83], [-0.7, 0.93], [0, 1.0], [0.8, 1.02], [1.6, 0.99], [2.4, 0.96], [3.06, 0.9]], 7),
  ...curva([[3.06, 0.87], [2.4, 0.93], [1.6, 0.955], [0.8, 0.985], [0, 0.965], [-0.7, 0.88], [-0.97, 0.825]], 7),
];
export const CARCASA_LPC: P2[] = [
  ...curva([[-1.0, 0.82], [-0.7, 0.845], [-0.3, 0.8], [-0.02, 0.7]], 6),
  ...curva([[-0.02, 0.655], [-0.3, 0.75], [-0.7, 0.8], [-0.98, 0.805]], 6),
];
export const CARCASA_HPC: P2[] = [
  ...curva([[0, 0.68], [0.3, 0.615], [0.8, 0.525], [1.14, 0.49]], 6),
  ...curva([[1.14, 0.448], [0.8, 0.478], [0.3, 0.565], [0, 0.63]], 6),
];
export const CARCASA_COMB: P2[] = [
  ...curva([[1.16, 0.5], [1.24, 0.6], [1.36, 0.645], [1.56, 0.64], [1.68, 0.6]], 6),
  ...curva([[1.68, 0.565], [1.56, 0.603], [1.36, 0.608], [1.26, 0.565], [1.17, 0.46]], 6),
];
export const LLAMA_EXT: P2[] = [
  ...curva([[1.25, 0.49], [1.3, 0.552], [1.42, 0.565], [1.56, 0.545], [1.67, 0.505]], 5),
  ...curva([[1.67, 0.492], [1.56, 0.531], [1.42, 0.55], [1.31, 0.537], [1.265, 0.485]], 5),
];
export const LLAMA_INT: P2[] = [
  ...curva([[1.25, 0.43], [1.3, 0.375], [1.42, 0.362], [1.56, 0.374], [1.67, 0.392]], 5),
  ...curva([[1.67, 0.378], [1.56, 0.36], [1.42, 0.347], [1.29, 0.362], [1.24, 0.425]], 5),
];
export const CARCASA_HPT: P2[] = [
  ...curva([[1.7, 0.605], [1.86, 0.6], [2.04, 0.615]], 4),
  ...curva([[2.04, 0.553], [1.86, 0.532], [1.7, 0.52]], 4),
];
export const CARCASA_LPT: P2[] = [
  ...curva([[2.06, 0.625], [2.4, 0.715], [2.75, 0.8], [3.04, 0.835]], 6),
  ...curva([[3.04, 0.795], [2.75, 0.757], [2.4, 0.67], [2.06, 0.565]], 6),
];
export const TOBERA: P2[] = [
  ...curva([[3.07, 0.9], [3.3, 0.85], [3.62, 0.74], [3.78, 0.675]], 6),
  ...curva([[3.78, 0.66], [3.6, 0.71], [3.3, 0.785], [3.07, 0.8]], 6),
];
export const CONO: P2[] = curva([[3.07, 0.42], [3.3, 0.415], [3.6, 0.35], [3.95, 0.2], [4.2, 0.07], [4.26, 0]], 7);
export const OJIVA: P2[] = curva([[-2.27, 0], [-2.24, 0.09], [-2.12, 0.22], [-1.93, 0.345], [-1.74, 0.425]], 7);

// ── Escalones: [x, radio en la raíz, radio en la punta, cuerda, número de álabes]
export type Escalon = {x: number; rh: number; rt: number; c: number; n: number; estator?: boolean};

const lin = (a: number, b: number, t: number) => a + (b - a) * t;
const tren = (n: number, x0: number, x1: number, rh: P2, rt: P2, c: P2, z: P2, estatorAntes: boolean): Escalon[] => {
  const out: Escalon[] = [], paso = (x1 - x0) / n;
  for (let i = 0; i < n; i++) {
    const t = n > 1 ? i / (n - 1) : 0, x = x0 + paso * (i + 0.28), xe = x + paso * 0.5;
    const e = {rh: lin(rh[0], rh[1], t), rt: lin(rt[0], rt[1], t), c: lin(c[0], c[1], t), n: Math.round(lin(z[0], z[1], t))};
    out.push({x: estatorAntes ? xe : x, ...e}, {x: estatorAntes ? x : xe, ...e, rh: e.rh + 0.012, n: e.n + 7, estator: true});
  }
  return out;
};

export const ETAPAS_LPC = tren(3, -0.96, -0.1, [0.565, 0.53], [0.8, 0.735], [0.15, 0.13], [52, 60], false);
export const ETAPAS_HPC = tren(9, 0.02, 1.13, [0.37, 0.392], [0.618, 0.452], [0.066, 0.046], [34, 70], false);
export const ETAPAS_HPT = tren(2, 1.7, 2.04, [0.395, 0.392], [0.517, 0.54], [0.088, 0.088], [62, 66], true);
export const ETAPAS_LPT = tren(5, 2.07, 3.02, [0.41, 0.45], [0.575, 0.785], [0.095, 0.11], [74, 84], true);
