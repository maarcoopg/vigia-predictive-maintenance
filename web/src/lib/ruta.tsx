import {useSyncExternalStore, type AnchorHTMLAttributes, type MouseEvent} from 'react';

const avisa = new Set<() => void>();
addEventListener('popstate', () => avisa.forEach((f) => f()));
const suscribe = (f: () => void) => { avisa.add(f); return () => { avisa.delete(f); }; };

export type Vista = {nombre: 'planta'} | {nombre: 'maquina'; id: string} | {nombre: 'alarmas'} | {nombre: 'como'} | {nombre: 'ahorro'} | {nombre: 'perdida'};
export function leer(ruta: string): Vista {
  const r = ruta.replace(/\/+$/, '') || '/';
  if (r === '/') return {nombre: 'planta'};
  if (r === '/alarmas') return {nombre: 'alarmas'};
  if (r === '/como-funciona') return {nombre: 'como'};
  if (r === '/ahorro') return {nombre: 'ahorro'};
  const m = r.match(/^\/maquina\/([\w-]+)$/);
  return m ? {nombre: 'maquina', id: m[1]} : {nombre: 'perdida'};
}
export function ir(a: string) {
  if (a === location.pathname) { scrollTo({top: 0, behavior: 'smooth'}); return; }
  history.pushState(null, '', a);
  scrollTo(0, 0);
  avisa.forEach((f) => f());
}
export const useRuta = () => useSyncExternalStore(suscribe, () => location.pathname);

/** Enlace normal que navega sin recargar; respeta abrir en otra pestaña. */
export function Enlace({href, onClick, ...p}: AnchorHTMLAttributes<HTMLAnchorElement> & {href: string}) {
  const pulsa = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault(); ir(href);
  };
  return <a href={href} onClick={pulsa} {...p} />;
}
