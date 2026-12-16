import type {Idioma} from '../i18n/meta';

export const TECHO = 125;

type Num = number | null | undefined;
/** Números, porcentajes y cantidades con unidad en el idioma de la página. */
function crea(idioma: Idioma) {
  const en = idioma === 'en', region = en ? 'en-GB' : 'es-ES';
  const nf = (d: number) => new Intl.NumberFormat(region, {minimumFractionDigits: d, maximumFractionDigits: d});
  const n0 = nf(0), n1 = nf(1), n2 = nf(2), n01 = new Intl.NumberFormat(region, {maximumFractionDigits: 1});
  const ent = (v: Num) => (v == null ? '–' : n0.format(Math.round(v)));
  /** El signo va separado en español y pegado en inglés. */
  const porciento = (v: string | number) => (en ? `${v}%` : `${v} %`);
  const ciclo = en ? ['cycle', 'cycles'] : ['ciclo', 'ciclos'];
  return {
    ent, porciento,
    dec: (v: Num) => (v == null ? '–' : n1.format(v).replace('-', '−')),
    dec2: (v: Num) => (v == null ? '–' : n2.format(v).replace('-', '−')),
    /** Proporción de 0 a 1 como porcentaje, con un decimal como mucho y sin partirse en dos líneas. */
    tasa: (v: number) => `${n01.format(v * 100)}${en ? '' : '\u00a0'}%`,
    entero: (v: number) => n0.format(v),
    /** Un decimal como mucho: 2 y no 2,0. */
    hasta1: (v: number) => n01.format(v),
    /** Las desviaciones llegan de 0 a 1, donde 1 equivale a 6 desviaciones típicas o más. */
    sigmas: (d: Num) => (d == null ? '–' : d >= 0.995 ? '> 6 σ' : `${n1.format(d * 6)} σ`),
    pct: (p: number) => porciento(p < 0.01 ? '< 1' : p > 0.99 ? '> 99' : n0.format(p * 100)),
    /** Cerca del techo el modelo solo sabe decir «queda mucha vida», y así se escribe. */
    vida: (v: number) => (v >= 120 ? '≥ 120' : ent(v)),
    ciclos: (n: number) => `${ent(n)} ${ciclo[Math.round(n) === 1 ? 0 : 1]}`,
    millones: (v: number) => (en ? `€${n01.format(v / 1e6)}M` : `${n01.format(v / 1e6)}\u00a0M\u00a0€`),
  };
}
export type Formato = ReturnType<typeof crea>;
export const FORMATO: Record<Idioma, Formato> = {es: crea('es'), en: crea('en')};
