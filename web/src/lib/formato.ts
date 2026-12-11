const nf = (d: number) => new Intl.NumberFormat('es-ES', {minimumFractionDigits: d, maximumFractionDigits: d});
const n0 = nf(0), n1 = nf(1), n2 = nf(2);
export const ent = (v: number | null | undefined) => (v == null ? '–' : n0.format(Math.round(v)));
export const dec = (v: number | null | undefined) => (v == null ? '–' : n1.format(v).replace('-', '−'));
export const dec2 = (v: number | null | undefined) => (v == null ? '–' : n2.format(v).replace('-', '−'));
/** Las desviaciones llegan de 0 a 1, donde 1 equivale a 6 desviaciones típicas o más. */
export const sigmas = (d: number | null | undefined) => (d == null ? '–' : d >= 0.995 ? '> 6 σ' : `${n1.format(d * 6)} σ`);
export const pct = (p: number) => (p < 0.01 ? '< 1 %' : p > 0.99 ? '> 99 %' : `${n0.format(p * 100)} %`);
export const TECHO = 125;
/** Cerca del techo el modelo solo sabe decir «queda mucha vida», y así se escribe. */
export const vida = (v: number) => (v >= 120 ? '≥ 120' : ent(v));
export const ciclos = (n: number) => `${ent(n)} ${Math.round(n) === 1 ? 'ciclo' : 'ciclos'}`;
