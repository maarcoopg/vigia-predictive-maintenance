/**
 * Simulador de costes: comparación de estrategias de mantenimiento sobre los motores simulados.
 * Los datos se piden solo al abrir la vista de ahorro.
 */
export const ESTRATEGIAS = ['correctivo', 'calendario', 'anomalias', 'predictivo', 'oraculo'] as const;
export type Estrategia = (typeof ESTRATEGIAS)[number];
export type Conjunto = 'FD001' | 'FD004';
type Medida = {coste_por_vuelo_normalizado: number; tasa_fallos: number; vuelos_tirados_medios: number};
export type Punto = {r: number; estrategias: Record<Estrategia, Medida>};
export type Costes = {
  config: {c_plan: number; r_default: number; d: number[]; ratios: number[]};
  subsets: Record<Conjunto, Record<string, Punto[]>>;
};

let promesa: Promise<Costes> | null = null;
export function cargarCostes() {
  promesa ??= fetch('/data/costs.json')
    .then((r) => { if (!r.ok) throw new Error(`costs.json: ${r.status}`); return r.json() as Promise<Costes>; })
    .catch((e) => { promesa = null; throw e; });
  return promesa;
}

/** Ahorro en % de A frente a B: positivo si A gasta menos. */
export const ahorro = (a: number, b: number) => 100 * (1 - a / b);

/** Punto de la rejilla para un cociente dado (la rejilla incluye exactamente 2 y 5). */
export const indiceDe = (ratios: number[], r: number) =>
  ratios.reduce((m, v, i) => (Math.abs(v - r) < Math.abs(ratios[m] - r) ? i : m), 0);

export type Fila = {
  clave: Estrategia;
  /** Coste por vuelo con el oráculo = 100. */
  relativo: number;
  /** Parte del coste que se va en fallos en servicio (cada motor paga una sola intervención). */
  parteFallos: number;
  fallos: number;
  tirados: number;
};
export function filas(p: Punto): Fila[] {
  const base = p.estrategias.oraculo.coste_por_vuelo_normalizado;
  return ESTRATEGIAS.map((clave) => {
    const e = p.estrategias[clave], f = e.tasa_fallos;
    return {
      clave, relativo: (100 * e.coste_por_vuelo_normalizado) / base,
      parteFallos: f === 0 ? 0 : (f * p.r) / (f * p.r + 1 - f),
      fallos: f, tirados: e.vuelos_tirados_medios,
    };
  });
}
