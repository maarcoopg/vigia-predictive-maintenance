import {createContext, useContext} from 'react';
import type {Flota, Maquina, Unidad} from './tipos';
import {ESTADO, estados, eventos, type Estado, type Evento} from './estado';

export type Viva = Maquina & {estados: Estado[]; eventos: Evento[]};
export type Planta = {flota: Flota; maquinas: Viva[]; eventos: Evento[]; max: number};

const pide = async <T,>(url: string): Promise<T> => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
};
export async function cargar(): Promise<Planta> {
  const flota = await pide<Flota>('/data/fleet.json');
  const maquinas = await Promise.all(flota.machines.map(async (m) => {
    const datos = await pide<Unidad>(`/data/${m.file}`), v = {...m, datos};
    return {...v, estados: estados(datos), eventos: eventos(v)};
  }));
  return {
    flota, maquinas, max: Math.max(...maquinas.map((m) => m.life - m.startCycle)),
    eventos: maquinas.flatMap((m) => m.eventos).sort((a, b) => a.t - b.t || a.ciclo - b.ciclo),
  };
}
export const Contexto = createContext<Planta>(null as unknown as Planta);
export const usePlanta = () => useContext(Contexto);

/** Posición (desde 0) de una máquina en el instante `t` del replay. */
export const indice = (m: Maquina, t: number) => Math.min(m.life, m.startCycle + t) - 1;
export function urgencia(a: Viva, b: Viva, t: number) {
  const i = indice(a, t), j = indice(b, t);
  return ESTADO[a.estados[i]].orden - ESTADO[b.estados[j]].orden || a.datos.p50[i] - b.datos.p50[j] || a.name.localeCompare(b.name);
}
/** Parte útil de la etiqueta de un sensor: descripción y unidad por separado. */
export function rotulo(label: string) {
  const m = label.match(/^(.*?)\s*\(([^()]*)\)\s*$/);
  return m ? {texto: m[1], unidad: /sin unidad|no indicada/.test(m[2]) ? '' : m[2]} : {texto: label, unidad: ''};
}
