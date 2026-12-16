import {useSyncExternalStore, type AnchorHTMLAttributes, type MouseEvent} from 'react';
import type {Idioma} from '../i18n/meta';

const avisa = new Set<() => void>();
addEventListener('popstate', () => avisa.forEach((f) => f()));
const suscribe = (f: () => void) => { avisa.add(f); return () => { avisa.delete(f); }; };

/** El inglés vive en las mismas rutas con el prefijo /en. El resto de la aplicación trabaja con la ruta sin prefijo. */
export const idiomaDe = (ruta: string): Idioma => (/^\/en(\/|$)/.test(ruta) ? 'en' : 'es');
export const sinIdioma = (ruta: string) => (idiomaDe(ruta) === 'en' ? ruta.slice(3) || '/' : ruta);
export const conIdioma = (ruta: string, idioma: Idioma) => (idioma === 'es' ? ruta : ruta === '/' ? '/en' : `/en${ruta}`);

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
  const otroIdioma = idiomaDe(a) !== idiomaDe(location.pathname);
  history.pushState(null, '', a);
  if (!otroIdioma) scrollTo(0, 0); // al cambiar de idioma se sigue leyendo por el mismo sitio
  avisa.forEach((f) => f());
}
/** Ruta completa, con el prefijo de idioma si lo lleva. */
export const useRuta = () => useSyncExternalStore(suscribe, () => location.pathname);

/**
 * Enlace normal que navega sin recargar; respeta abrir en otra pestaña. `href` va sin prefijo de idioma:
 * lleva al idioma actual, o al que se pida en `a`.
 */
export function Enlace({href, a, onClick, ...p}: AnchorHTMLAttributes<HTMLAnchorElement> & {href: string; a?: Idioma}) {
  const actual = idiomaDe(useRuta()), destino = conIdioma(href, a ?? actual);
  const pulsa = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault(); ir(destino);
  };
  return <a href={destino} onClick={pulsa} {...p} />;
}
