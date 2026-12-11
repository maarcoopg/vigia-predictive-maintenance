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
 * Estado por ciclo. Para cambiar hacen falta tres ciclos seguidos al otro lado del límite, y para
 * volver atrás hay que superarlo en un 10 %: así un valor aislado no hace parpadear la pantalla.
 */
export function estados(u: Unidad): Estado[] {
  const L = u.p50.length, out: Estado[] = [];
  let bajo60 = false, bajo30 = false;
  const tres = (i: number, f: (v: number) => boolean) => i >= 2 && f(u.p50[i]) && f(u.p50[i - 1]) && f(u.p50[i - 2]);
  for (let i = 0; i < L; i++) {
    if (bajo60) { if (tres(i, (v) => v > LIMITE.vigilancia * 1.1)) bajo60 = false; } else if (tres(i, (v) => v <= LIMITE.vigilancia)) bajo60 = true;
    if (bajo30) { if (tres(i, (v) => v > LIMITE.alta * 1.1)) bajo30 = false; } else if (tres(i, (v) => v <= LIMITE.alta)) bajo30 = true;
    out.push(i === L - 1 ? 'fin' : bajo30 ? 'alta' : bajo60 || u.alert[i] ? 'vigilancia' : 'normal');
  }
  return out;
}

export type Prioridad = 'alta' | 'media' | 'baja' | 'fin';
export type Evento = {id: string; maquina: string; nombre: string; ciclo: number; t: number; prio: Prioridad; texto: string; detalle: string; zona?: Zona; queda: number};
export const PRIORIDAD: Record<Prioridad, string> = {alta: 'Alta', media: 'Media', baja: 'Baja', fin: 'Fin'};

/** Registro completo de una máquina. La pantalla solo enseña lo ocurrido hasta el ciclo actual. */
export function eventos(m: Maquina): Evento[] {
  const u = m.datos, out: Evento[] = [];
  const pon = (i: number, clave: string, prio: Prioridad, texto: string, detalle: string, zona?: Zona) =>
    out.push({id: `${m.id}-${clave}`, maquina: m.id, nombre: m.name, ciclo: i + 1, t: Math.max(0, i + 1 - m.startCycle), prio, texto, detalle, zona, queda: u.rul[i]});
  const primero = (f: (i: number) => boolean) => { for (let i = 0; i < m.life; i++) if (f(i)) return i; return -1; };
  if (m.alertCycle) pon(m.alertCycle - 1, 'anomalia', 'media', 'Anomalía sostenida', 'La puntuación supera el umbral durante 5 ciclos seguidos');
  const cruza = (n: number) => primero((i) => i >= 2 && [0, 1, 2].every((k) => u.p50[i - k] <= n));
  const c60 = cruza(LIMITE.vigilancia), c30 = cruza(LIMITE.alta);
  if (c60 >= 0) pon(c60, 'rul60', 'media', 'Vida restante por debajo de 60 ciclos', 'Estimación central del modelo, 3 ciclos seguidos');
  if (c30 >= 0) pon(c30, 'rul30', 'alta', 'Vida restante por debajo de 30 ciclos', 'Estimación central del modelo, 3 ciclos seguidos');
  for (const z of ZONAS) {
    const s = u.zones[z];
    const i = primero((j) => j >= 4 && [0, 1, 2, 3, 4].every((k) => (s[j - k] ?? 0) >= UMBRAL_DESV));
    if (i >= 0) pon(i, `zona-${z}`, 'baja', `Sensores desviados: ${NOMBRE[z].largo.toLowerCase()}`, 'Más de 3 σ durante 5 ciclos seguidos', z);
  }
  pon(m.life - 1, 'fin', 'fin', 'Fin de la serie', 'El motor simulado llega al fallo en este ciclo');
  return out;
}
