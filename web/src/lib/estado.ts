import {NOMBRE, ZONAS, type Zona} from '../motor/perfil';
import type {Maquina, Unidad} from './tipos';
import {UMBRAL_DESV} from './color';

export type Estado = 'normal' | 'vigilancia' | 'alta' | 'fin';
export const ESTADO: Record<Estado, {texto: string; orden: number}> = {
  alta: {texto: 'Prioridad alta', orden: 0}, vigilancia: {texto: 'Vigilancia', orden: 1},
  normal: {texto: 'Normal', orden: 2}, fin: {texto: 'Serie terminada', orden: 3},
};
export const LIMITE = {vigilancia: 60, alta: 30};

/**
 * Si la estimación está por debajo de `n` en cada ciclo. Para cambiar hacen falta tres ciclos seguidos
 * al otro lado del límite, y para volver atrás hay que superarlo en un 10 %: así un valor aislado no
 * hace parpadear la pantalla. Lo usan el estado y las alarmas, para que no se contradigan.
 */
function debajo(p50: number[], n: number): boolean[] {
  const tres = (i: number, f: (v: number) => boolean) => i >= 2 && f(p50[i]) && f(p50[i - 1]) && f(p50[i - 2]);
  let dentro = false;
  return p50.map((_, i) => (dentro = dentro ? !tres(i, (v) => v > n * 1.1) : tres(i, (v) => v <= n)));
}

export function estados(u: Unidad): Estado[] {
  const bajo60 = debajo(u.p50, LIMITE.vigilancia), bajo30 = debajo(u.p50, LIMITE.alta), L = u.p50.length;
  return u.p50.map((_, i) => (i === L - 1 ? 'fin' : bajo30[i] ? 'alta' : bajo60[i] || u.alert[i] ? 'vigilancia' : 'normal'));
}

/** Cinco ciclos seguidos por encima del umbral para entrar y cinco por debajo para salir. */
function desviada(s: (number | null)[]): boolean[] {
  const cinco = (i: number, f: (v: number) => boolean) => i >= 4 && [0, 1, 2, 3, 4].every((k) => f(s[i - k] ?? 0));
  let dentro = false;
  return s.map((_, i) => (dentro = dentro ? !cinco(i, (v) => v < UMBRAL_DESV) : cinco(i, (v) => v >= UMBRAL_DESV)));
}

export type Prioridad = 'alta' | 'media' | 'baja' | 'fin';
export type Evento = {id: string; maquina: string; nombre: string; ciclo: number; t: number; prio: Prioridad; texto: string; detalle: string; zona?: Zona; queda: number};
export const PRIORIDAD: Record<Prioridad, string> = {alta: 'Alta', media: 'Media', baja: 'Baja', fin: 'Fin'};

/** Registro completo de una máquina. La pantalla solo enseña lo ocurrido hasta el ciclo actual. */
export function eventos(m: Maquina): Evento[] {
  const u = m.datos, out: Evento[] = [];
  const pon = (i: number, clave: string, prio: Prioridad, texto: string, detalle: string, zona?: Zona) =>
    out.push({id: `${m.id}-${clave}-${i + 1}`, maquina: m.id, nombre: m.name, ciclo: i + 1, t: Math.max(0, i + 1 - m.startCycle), prio, texto, detalle, zona, queda: u.rul[i]});
  // Un aviso por cada entrada: si la máquina se recupera y recae, la recaída vuelve a avisar.
  const entradas = (s: boolean[], f: (i: number) => void) => s.forEach((v, i) => { if (v && !s[i - 1]) f(i); });
  entradas(u.alert.map(Boolean), (i) => pon(i, 'anomalia', 'media', 'Anomalía sostenida', 'La puntuación supera el umbral durante 5 ciclos seguidos'));
  entradas(debajo(u.p50, LIMITE.vigilancia), (i) => pon(i, 'rul60', 'media', 'Vida restante por debajo de 60 ciclos', 'Estimación central del modelo, 3 ciclos seguidos'));
  entradas(debajo(u.p50, LIMITE.alta), (i) => pon(i, 'rul30', 'alta', 'Vida restante por debajo de 30 ciclos', 'Estimación central del modelo, 3 ciclos seguidos'));
  for (const z of ZONAS) entradas(desviada(u.zones[z]), (i) => pon(i, `zona-${z}`, 'baja', `Sensores desviados: ${NOMBRE[z].largo.toLowerCase()}`, 'Más de 3 σ durante 5 ciclos seguidos', z));
  pon(m.life - 1, 'fin', 'fin', 'Fin de la serie', 'El motor simulado llega al fallo en este ciclo');
  return out;
}
