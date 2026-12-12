import {ent} from './formato';
import {nivel} from './color';

/** Traducciones a lenguaje llano de los números grandes de la pantalla. */
export function fraseVida(p50: number, p10: number, p90: number) {
  if (p50 >= 120) return 'Le queda mucha vida: más de 120 vuelos. Con tanto margen el modelo no afina más.';
  return `El modelo calcula que aguantará unos ${ent(p50)} vuelos más. En 8 de cada 10 casos como este, la cifra real queda entre ${ent(p10)} y ${ent(p90)}.`;
}

export function fraseRiesgo(p: number) {
  if (p < 0.01) return 'Prácticamente ningún motor en esta situación fallaría en los próximos 30 vuelos.';
  if (p > 0.99) return 'Casi todos los motores en esta situación fallarían en los próximos 30 vuelos.';
  const n = Math.round(p * 100);
  return `De cada 100 motores en esta situación, ${n === 1 ? 'uno fallaría' : `unos ${n} fallarían`} en los próximos 30 vuelos.`;
}

export function fraseDesv(d: number | null | undefined) {
  const n = nivel(d);
  if (n === 0) return 'Sus sensores se mueven dentro de lo habitual en un motor sano.';
  if (n === 1) return 'Algún sensor se sale de lo habitual: conviene vigilar esta zona.';
  return 'Algún sensor está muy lejos de lo habitual: es la zona que más ha cambiado.';
}
