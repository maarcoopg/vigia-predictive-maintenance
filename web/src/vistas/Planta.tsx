import {useMemo, useState} from 'react';
import {motion, useReducedMotion} from 'motion/react';
import {ArrowRight} from 'lucide-react';
import {Cifra, Semaforo} from '../comp/ui';
import {Ayuda} from '../comp/Ayuda';
import {Enlace} from '../lib/ruta';
import {indice, usePlanta, type Viva} from '../lib/datos';
import {TECHO} from '../lib/formato';
import {useIdioma} from '../i18n';
import MotorSVG from '../motor/MotorSVG';
import {ZONAS, type Zona} from '../motor/perfil';

export function TextoPlanta({maquina, ciclo}: {maquina: Viva; ciclo: number}) {
  const {tx: {planta: tx}, f: {ent, vida}} = useIdioma();
  const {maquinas} = usePlanta(), u = maquina.datos, i = ciclo - 1, fin = ciclo >= maquina.life;
  return (
    <div className="portada">
      <p className="antetitulo">{tx.antetitulo}<Ayuda t="replay" /></p>
      <h1 tabIndex={-1}>{tx.titulo}</h1>
      <p>{tx.entrada(maquinas.length)}</p>
      <div className="en-pantalla">
        <p className="cual">{tx.enPantalla(maquina.name, fin)}</p>
        {!fin && <>
          <p className="resta"><strong><Cifra valor={u.p50[i]} formato={vida} /></strong> {tx.resta}<Ayuda t="vida" /></p>
          <p className="llano">{u.p50[i] >= 120 ? tx.mucha : tx.margen(ent(u.p10[i]), ent(u.p90[i]))}</p>
        </>}
        <Enlace href={`/maquina/${maquina.id}`} className="boton">{tx.abrir(maquina.name)}<ArrowRight size={17} /></Enlace>
      </div>
    </div>
  );
}

const ORDENES = ['urgencia', 'nombre', 'vida'] as const;
type Orden = (typeof ORDENES)[number];

export function VistaPlanta({orden, t}: {orden: Viva[]; t: number}) {
  const tx = useIdioma().tx.planta;
  const {flota} = usePlanta(), [por, ponPor] = useState<Orden>('urgencia'), quieto = useReducedMotion();
  const tOrden = t - (t % 4);
  const lista = useMemo(() => {
    if (por === 'urgencia') return orden;
    const p = (m: Viva) => { const i = indice(m, tOrden); return i + 1 >= m.life ? 1e3 : m.datos.p50[i]; };
    return [...orden].sort((a, b) => (por === 'vida' ? p(a) - p(b) : 0) || a.name.localeCompare(b.name));
  }, [orden, por, tOrden]);
  const cuenta = (e: string) => orden.filter((m) => m.estados[indice(m, t)] === e).length;
  return (
    <section className="hoja flota" aria-labelledby="t-flota">
      <div className="encabezado">
        <div>
          <h2 id="t-flota">{tx.flota}<Ayuda t="estado" claro /></h2>
          <p className="resumen">{tx.resumen(cuenta('alta'), cuenta('vigilancia'), cuenta('normal'), cuenta('fin'))}</p>
        </div>
        <div className="ordenar" role="radiogroup" aria-label={tx.ordenar}>
          <span aria-hidden="true">{tx.ordenar}</span>
          {ORDENES.map((o) => <button key={o} type="button" role="radio" aria-checked={por === o} onClick={() => ponPor(o)}>{tx.orden[o]}</button>)}
        </div>
      </div>
      <div className="cabeza" aria-hidden="true">
        <span>{tx.cabeza.estado}</span><span>{tx.cabeza.maquina}</span><span>{tx.cabeza.desviacion}</span>
        <span className="regla">{[0, 30, 60, 90, TECHO].map((v) => <i key={v} style={{left: `${(v / TECHO) * 100}%`}}>{v}</i>)}</span>
        <span className="der">{tx.cabeza.vida}</span><span />
      </div>
      <ul className="filas">
        {lista.map((m) => <motion.li key={m.id} layout={quieto ? false : 'position'} transition={{duration: 0.5, ease: [0.22, 1, 0.36, 1]}}><Fila m={m} t={t} /></motion.li>)}
      </ul>
      <p className="nota">{tx.nota(TECHO, [...new Set(flota.machines.map((m) => m.subset))])}</p>
    </section>
  );
}

function Fila({m, t}: {m: Viva; t: number}) {
  const {tx: {planta: tx}, f: {ciclos, ent, vida}} = useIdioma();
  const i = indice(m, t), u = m.datos, e = m.estados[i], fin = e === 'fin';
  const zonas = useMemo(() => Object.fromEntries(ZONAS.map((z) => [z, u.zones[z][i]])) as Record<Zona, number | null>, [u, i]);
  const x = (v: number) => `${(v / TECHO) * 100}%`;
  return (
    <Enlace href={`/maquina/${m.id}`} className={`fila ${e}`}>
      <Semaforo estado={e} />
      <span className="quien"><motion.b layoutId={`nombre-${m.id}`}>{m.name}</motion.b><small>{tx.ciclo(i + 1)}</small></span>
      <MotorSVG zonas={zonas} base="#9ba3a0" neutra="#b3bab7" className="mini-motor" />
      <span className="intervalo" aria-hidden="true">
        <i className="lim" style={{left: x(30)}} /><i className="lim" style={{left: x(60)}} />
        {!fin && <><i className="tramo" style={{left: x(u.p10[i]), right: `${100 - (u.p90[i] / TECHO) * 100}%`}} /><i className="centro" style={{left: x(u.p50[i])}} /></>}
      </span>
      <span className="queda">
        {fin ? <><b>0</b><small>{tx.falloEn(m.life)}</small></> : <><b><Cifra valor={u.p50[i]} formato={vida} /></b><small>{tx.entreCorto(ent(u.p10[i]), ciclos(u.p90[i]))}</small></>}
      </span>
      <ArrowRight size={18} className="flecha" aria-hidden="true" />
    </Enlace>
  );
}
