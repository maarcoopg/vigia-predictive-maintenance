import {useSyncExternalStore} from 'react';

/**
 * Reloj común del replay. `t` cuenta los ciclos transcurridos desde el arranque y cada máquina
 * suma los suyos a partir de su ciclo inicial. La pantalla se repinta una vez por ciclo.
 */
export const VELOCIDADES = [1, 4, 12];
export type Reloj = {t: number; max: number; marcha: boolean; vel: number; vuelta: number};

const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
let s: Reloj = {t: 0, max: 0, marcha: !quieto, vel: 1, vuelta: 0};
let fino = 0, antes = 0, raf = 0;
const oyen = new Set<() => void>();
const pon = (n: Partial<Reloj>) => { s = {...s, ...n}; oyen.forEach((f) => f()); };

function paso(ahora: number) {
  raf = requestAnimationFrame(paso);
  const dt = antes ? Math.min(0.25, (ahora - antes) / 1000) : 0;
  antes = ahora;
  fino += dt * s.vel;
  if (fino >= s.max) { fino = s.max; parar(); pon({t: s.max, marcha: false}); return; }
  if (Math.floor(fino) !== s.t) pon({t: Math.floor(fino)});
}
const arrancar = () => { if (!raf) { antes = 0; raf = requestAnimationFrame(paso); } };
const parar = () => { cancelAnimationFrame(raf); raf = 0; };

export const reloj = {
  iniciar(max: number) { pon({max}); if (s.marcha) arrancar(); },
  alternar() {
    if (s.marcha) { parar(); pon({marcha: false}); return; }
    if (s.t >= s.max) { fino = 0; pon({t: 0, vuelta: s.vuelta + 1}); }
    pon({marcha: true}); arrancar();
  },
  irA(t: number) { fino = Math.min(s.max, Math.max(0, t)); pon({t: Math.floor(fino)}); },
  velocidad(vel: number) { pon({vel}); },
  reiniciar() { fino = 0; pon({t: 0, vuelta: s.vuelta + 1}); },
};
export const useReloj = () => useSyncExternalStore((f) => { oyen.add(f); return () => { oyen.delete(f); }; }, () => s);
