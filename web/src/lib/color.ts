/**
 * Escala de desviación. El color solo aparece cuando algo se aparta de lo normal: hasta 2,7 σ
 * la pieza conserva su color, en torno a 3 σ entra el ámbar y hacia 5 σ llega al rojo.
 */
export const AMBAR = '#f5a300';
export const ROJO = '#e5301c';
export const UMBRAL_DESV = 0.5; // 3 σ
export const UMBRAL_ALTA = 0.75; // 4,5 σ

const rampa = (a: number, b: number, v: number) => Math.min(1, Math.max(0, (v - a) / (b - a)));
const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const A = hex(AMBAR), R = hex(ROJO);

/** Cuánto color (0..1) y qué tono le toca a una desviación de 0 a 1. */
export function tinte(d: number | null | undefined) {
  const v = d ?? 0, k = rampa(0.45, 0.54, v), t = rampa(0.56, 0.82, v);
  return {k, rgb: A.map((a, i) => Math.round(a + (R[i] - a) * t)) as [number, number, number]};
}
export function mezcla(base: string, d: number | null | undefined) {
  const {k, rgb} = tinte(d), b = hex(base);
  return `rgb(${b.map((x, i) => Math.round(x + (rgb[i] - x) * k)).join(' ')})`;
}
export const nivel = (d: number | null | undefined) => ((d ?? 0) >= UMBRAL_ALTA ? 2 : (d ?? 0) >= UMBRAL_DESV ? 1 : 0);
export const TEXTO_NIVEL = ['dentro de lo normal', 'sensores desviados', 'sensores muy desviados'];
