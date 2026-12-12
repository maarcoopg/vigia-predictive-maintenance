import {useEffect, useRef, type ReactNode} from 'react';
import {animate, useReducedMotion} from 'motion/react';
import {Pause, Play, RotateCcw} from 'lucide-react';
import {ESTADO, type Estado, type Prioridad} from '../lib/estado';
import {usePlanta} from '../lib/datos';
import {reloj, useReloj, VELOCIDADES} from '../lib/replay';
import {Enlace} from '../lib/ruta';
import {Ayuda} from './Ayuda';

/** Marca: la espiral blanca que llevan pintada las ojivas para saber si el fan está girando. */
export function Marca({tam = 30}: {tam?: number}) {
  return (
    <svg width={tam} height={tam} viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="18.6" fill="none" stroke="currentColor" strokeWidth="2.2" />
      <path d="M22.0 18.6L22.7 19.0L23.3 19.5L23.7 20.3L24.0 21.3L23.9 22.4L23.6 23.6L22.9 24.7L21.9 25.6L20.6 26.3L19.1 26.6L17.4 26.6L15.8 26.2L14.2 25.3L12.8 24.0L11.7 22.3L11.1 20.4L10.9 18.3L11.2 16.1L12.1 14.0L13.5 12.1L15.3 10.5L17.5 9.4L20.0 8.8L22.6 8.9L25.2 9.5L27.7 10.8L29.8 12.6L31.5 14.9L32.6 17.7L33.1 20.6L32.8 23.7L31.9 26.6L30.2 29.3L28.0 31.7L27.8 31.5L29.9 29.0L31.3 26.3L32.0 23.4L32.0 20.6L31.3 17.9L30.1 15.5L28.4 13.6L26.5 12.2L24.3 11.4L22.1 11.0L20.0 11.2L18.1 11.9L16.5 12.9L15.2 14.3L14.4 15.8L13.9 17.3L13.9 18.9L14.2 20.3L14.8 21.5L15.6 22.5L16.5 23.2L17.5 23.6L18.6 23.7L19.5 23.6L20.3 23.3L20.9 22.8L21.4 22.3L21.7 21.7L21.7 21.1L21.6 20.6L21.4 20.1L21.1 19.8L20.8 19.7L20.5 19.7Z" fill="currentColor" />
    </svg>
  );
}

/** Forma, texto y color van juntos: el estado se reconoce también sin distinguir colores. */
export function Forma({tipo, tam = 16}: {tipo: Estado | Prioridad; tam?: number}) {
  const c = `forma ${tipo}`;
  return (
    <svg width={tam} height={tam} viewBox="0 0 16 16" className={c} aria-hidden="true">
      {tipo === 'alta' ? <path d="M8 .8 15.200 8 8 15.200.8 8Z" />
        : tipo === 'vigilancia' || tipo === 'media' ? <path d="M8 1.600 15.200 14.400H.8Z" />
        : tipo === 'fin' ? <path d="M3.200 3.200h9.600v9.600H3.200Z" />
        : <circle cx="8" cy="8" r="5" />}
    </svg>
  );
}
export const Semaforo = ({estado}: {estado: Estado}) => <span className={`semaforo ${estado}`}><Forma tipo={estado} />{ESTADO[estado].texto}</span>;

/** Cifra que se desliza hasta su nuevo valor en lugar de saltar. */
export function Cifra({valor, formato}: {valor: number; formato: (v: number) => string}) {
  const ref = useRef<HTMLSpanElement>(null), ahora = useRef(valor), quieto = useReducedMotion();
  useEffect(() => {
    const pinta = (v: number) => { ahora.current = v; if (ref.current) ref.current.textContent = formato(v); };
    if (quieto || Math.abs(valor - ahora.current) < 0.5) { pinta(valor); return; }
    const a = animate(ahora.current, valor, {duration: 0.45, ease: [0.22, 1, 0.36, 1], onUpdate: pinta});
    return () => a.stop();
  }, [valor, formato, quieto]);
  return <span ref={ref}>{formato(ahora.current)}</span>;
}

export function Interruptor({activo, onCambia, children}: {activo: boolean; onCambia: (v: boolean) => void; children: ReactNode}) {
  return (
    <button type="button" role="switch" aria-checked={activo} className="interruptor" onClick={() => onCambia(!activo)}>
      <span className="pista"><span /></span>{children}
    </button>
  );
}

// Secciones de la web. «corto» es el nombre que cabe en un móvil estrecho.
const SECCIONES: {href: string; texto: string; corto?: string}[] = [
  {href: '/', texto: 'Planta'},
  {href: '/alarmas', texto: 'Alarmas'},
  {href: '/ahorro', texto: 'Ahorro'},
  {href: '/como-funciona', texto: 'Cómo funciona', corto: 'Método'},
];
export function Cabecera({ruta, pendientes}: {ruta: string; pendientes: number}) {
  return (
    <header className="cabecera">
      <Enlace href="/" className="marca"><Marca /><span>Vigía</span></Enlace>
      <nav aria-label="Secciones">
        {SECCIONES.map((s) => {
          const aqui = s.href === '/' ? ruta === '/' || ruta.startsWith('/maquina') : ruta.startsWith(s.href);
          return (
            <Enlace key={s.href} href={s.href} aria-current={aqui ? 'page' : undefined}>
              {s.corto ? <><span className="largo">{s.texto}</span><span className="corto">{s.corto}</span></> : s.texto}{s.href === '/alarmas' && pendientes > 0 && <span className="cuenta"><span className="sr">, sin reconocer: </span>{pendientes}</span>}
            </Enlace>
          );
        })}
      </nav>
    </header>
  );
}

export function Barra({motor}: {motor?: {nombre: string; ciclo: number}}) {
  const {t, max, marcha, vel} = useReloj(), {eventos} = usePlanta();
  const marcas = eventos.filter((e) => e.t <= t && (e.prio === 'alta' || e.prio === 'media'));
  return (
    <section className={`barra${motor ? " con-motor" : ""}`} aria-label="Control del replay">
      <p className="aviso">Replay de datos simulados por la NASA</p>
      <div className="mandos">
        <button type="button" className="principal" onClick={reloj.alternar} aria-label={marcha ? 'Pausar el replay' : 'Reproducir el replay'}>
          {marcha ? <Pause size={18} fill="currentColor" strokeWidth={0} /> : <Play size={18} fill="currentColor" strokeWidth={0} />}
        </button>
        <button type="button" onClick={reloj.reiniciar} aria-label="Volver al inicio del replay"><RotateCcw size={17} /></button>
      </div>
      <div className="tiempo">
        <div className="marcas" aria-hidden="true">
          {marcas.map((e) => <i key={e.id} className={e.prio} style={{left: `${(e.t / max) * 100}%`}} />)}
        </div>
        <input type="range" min={0} max={max} step={1} value={t} onChange={(e) => reloj.irA(+e.target.value)} aria-label="Posición del replay, en ciclos"
          aria-valuetext={`${t} de ${max} ciclos`} style={{'--p': `${max ? (t / max) * 100 : 0}%`} as React.CSSProperties} />
      </div>
      {motor
        ? <p className="lectura"><b>{motor.nombre} · vuelo {motor.ciclo}</b> reloj de la flota +{t}<Ayuda t="reloj" /></p>
        : <p className="lectura"><b>+{t}</b> de {max} vuelos del reloj de la flota<Ayuda t="reloj" /></p>}
      <div className="velocidad" role="radiogroup" aria-label="Velocidad del replay">
        {VELOCIDADES.map((v) => (
          <button key={v} type="button" role="radio" aria-checked={vel === v} onClick={() => reloj.velocidad(v)} title={`${v} ${v === 1 ? 'ciclo' : 'ciclos'} por segundo`}>
            ×{v}<span className="sr">, {v} ciclos por segundo</span>
          </button>
        ))}
      </div>
    </section>
  );
}

export function Pie() {
  return (
    <footer className="pie">
      <p>
        Datos: NASA C-MAPSS, simulación de motores turbofán llevados hasta el fallo (Saxena y Goebel, 2008). Ninguna lectura procede de
        un motor en servicio y ninguna conclusión vale como criterio de mantenimiento.
      </p>
      <p className="autor">
        Marco Padilla Gómez
        <a href="https://maarcoopg.es" target="_blank" rel="noreferrer">maarcoopg.es</a>
        <a href="https://github.com/maarcoopg" target="_blank" rel="noreferrer">github.com/maarcoopg</a>
      </p>
    </footer>
  );
}
