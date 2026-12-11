import {useEffect, useRef} from 'react';
import {motion, useReducedMotion} from 'motion/react';
import {X} from 'lucide-react';
import {Grafica} from './Grafica';
import {NOMBRE, type Zona} from '../motor/perfil';
import {nivel, TEXTO_NIVEL} from '../lib/color';
import {dec, dec2, sigmas} from '../lib/formato';
import {rotulo, usePlanta, type Viva} from '../lib/datos';

/** Escala común a los sensores de una zona, para que se puedan comparar entre sí. */
export function escala(series: (number | null)[][], ciclo: number): [number, number] {
  let m = 3;
  for (const s of series) for (let i = 0; i < ciclo; i++) m = Math.max(m, Math.abs(s[i] ?? 0));
  const t = Math.ceil(m);
  return [-t, t];
}

export function SensorMini({maquina, clave, ciclo, dom, xMax}: {maquina: Viva; clave: string; ciclo: number; dom: [number, number]; xMax: number}) {
  const {flota} = usePlanta(), s = flota.sensors[clave], y = maquina.datos.sensors[clave], {texto} = rotulo(s.label);
  return (
    <li className="sensor">
      <p><b>{s.name}</b><span>{texto}</span><output>{dec(y[ciclo - 1])}</output></p>
      <Grafica mini titulo={`${s.name}, ${texto}`} lineas={[{nombre: s.name, y, clase: 'sensor'}]} ciclo={ciclo} xMax={xMax} dom={dom} marcasY={[0]} alto={58} formato={dec2} />
    </li>
  );
}

export function PanelZona({zona, maquina, ciclo, xMax, onCierra}: {zona: Zona; maquina: Viva; ciclo: number; xMax: number; onCierra: () => void}) {
  const {flota} = usePlanta(), quieto = useReducedMotion(), cerrar = useRef<HTMLButtonElement>(null);
  const claves = Object.keys(flota.sensors).filter((k) => flota.sensors[k].zone === zona && maquina.datos.sensors[k]);
  const d = maquina.datos.zones[zona][ciclo - 1], n = nivel(d);
  const dom = escala(claves.map((k) => maquina.datos.sensors[k]), ciclo);
  useEffect(() => {
    const f = (e: KeyboardEvent) => { if (e.key === 'Escape') onCierra(); };
    addEventListener('keydown', f); return () => removeEventListener('keydown', f);
  }, [onCierra]);
  return (
    <motion.aside className="panel-zona" aria-label={`Sensores: ${NOMBRE[zona].largo}`}
      initial={quieto ? {opacity: 0} : {opacity: 0, x: 36}} animate={{opacity: 1, x: 0}} exit={quieto ? {opacity: 0} : {opacity: 0, x: 24}}
      transition={{duration: 0.28, ease: [0.22, 1, 0.36, 1]}}>
      <header>
        <h2>{NOMBRE[zona].largo}</h2>
        <button type="button" ref={cerrar} onClick={onCierra} aria-label="Cerrar los sensores de la zona"><X size={18} /></button>
      </header>
      <p className={`lectura-zona n${n}`}><b>{sigmas(d)}</b> {n ? (n === 2 ? 'Sensores de esta zona muy desviados' : 'Sensores de esta zona desviados') : 'Sensores de esta zona dentro de lo normal'}</p>
      {claves.length ? (
        <ul>{claves.map((k) => <SensorMini key={k} maquina={maquina} clave={k} ciclo={ciclo} dom={dom} xMax={xMax} />)}</ul>
      ) : <p className="nota">En esta máquina los sensores de la zona no varían y se han descartado.</p>}
      <p className="nota">
        Valores normalizados por régimen de vuelo; 0 es la media. La desviación de la zona es la mayor de sus sensores frente al
        estado sano, suavizada con 5 ciclos. Señala qué sensores se apartan, no identifica una pieza averiada.
      </p>
      <span className="sr" role="status">{TEXTO_NIVEL[n]}</span>
    </motion.aside>
  );
}
