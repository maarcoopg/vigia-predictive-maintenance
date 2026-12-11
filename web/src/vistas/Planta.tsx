import {useMemo, useState} from 'react';
import {motion, useReducedMotion} from 'motion/react';
import {ArrowRight} from 'lucide-react';
import {Cifra, Semaforo} from '../comp/ui';
import {Enlace} from '../lib/ruta';
import {indice, usePlanta, type Viva} from '../lib/datos';
import {ciclos, ent, TECHO, vida} from '../lib/formato';
import MotorSVG from '../motor/MotorSVG';
import {ZONAS, type Zona} from '../motor/perfil';

export function TextoPlanta({maquina, ciclo}: {maquina: Viva; ciclo: number}) {
  const {maquinas} = usePlanta(), u = maquina.datos, i = ciclo - 1, fin = ciclo >= maquina.life;
  return (
    <div className="portada">
      <h1 tabIndex={-1}>{maquinas.length} motores de avión, vigilados ciclo a ciclo</h1>
      <p>Vigía estima cuánta vida le queda a cada motor y señala qué sensores se apartan de lo normal, con margen para programar la parada.</p>
      <div className="en-pantalla">
        <p className="cual">En pantalla, <b>{maquina.name}</b>: {fin ? 'última serie de la flota en terminar' : 'la más urgente de la flota'}</p>
        {!fin && <p className="resta"><strong><Cifra valor={u.p50[i]} formato={vida} /></strong> ciclos de vida restante <span>entre {ent(u.p10[i])} y {ent(u.p90[i])}</span></p>}
        <Enlace href={`/maquina/${maquina.id}`} className="boton">Abrir ficha de {maquina.name}<ArrowRight size={17} /></Enlace>
      </div>
    </div>
  );
}

const ORDENES = [{id: 'urgencia', texto: 'Urgencia'}, {id: 'nombre', texto: 'Máquina'}, {id: 'vida', texto: 'Vida restante'}] as const;
type Orden = (typeof ORDENES)[number]['id'];

export function VistaPlanta({orden, t}: {orden: Viva[]; t: number}) {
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
          <h2 id="t-flota">Estado de la flota</h2>
          <p className="resumen">{cuenta('alta')} en prioridad alta, {cuenta('vigilancia')} en vigilancia, {cuenta('normal')} en estado normal y {cuenta('fin')} con la serie terminada.</p>
        </div>
        <div className="ordenar" role="radiogroup" aria-label="Ordenar por">
          <span aria-hidden="true">Ordenar por</span>
          {ORDENES.map((o) => <button key={o.id} type="button" role="radio" aria-checked={por === o.id} onClick={() => ponPor(o.id)}>{o.texto}</button>)}
        </div>
      </div>
      <div className="cabeza" aria-hidden="true">
        <span>Estado</span><span>Máquina</span><span>Desviación por zona</span>
        <span className="regla">{[0, 30, 60, 90, TECHO].map((v) => <i key={v} style={{left: `${(v / TECHO) * 100}%`}}>{v}</i>)}</span>
        <span className="der">Vida restante</span><span />
      </div>
      <ul className="filas">
        {lista.map((m) => <motion.li key={m.id} layout={quieto ? false : 'position'} transition={{duration: 0.5, ease: [0.22, 1, 0.36, 1]}}><Fila m={m} t={t} /></motion.li>)}
      </ul>
      <p className="nota">
        La barra marca el intervalo del modelo (entre el 10 % y el 90 %) y la raya gruesa, su estimación central. El modelo no distingue por
        encima de {TECHO} ciclos. Prioridad alta: 30 ciclos o menos. Vigilancia: 60 o menos, o anomalía sostenida. Las máquinas salen de
        los conjuntos {[...new Set(flota.machines.map((m) => m.subset))].join(' y ')}, elegidas por regla para incluir también las que el modelo predice peor.
      </p>
    </section>
  );
}

function Fila({m, t}: {m: Viva; t: number}) {
  const i = indice(m, t), u = m.datos, e = m.estados[i], fin = e === 'fin';
  const zonas = useMemo(() => Object.fromEntries(ZONAS.map((z) => [z, u.zones[z][i]])) as Record<Zona, number | null>, [u, i]);
  const x = (v: number) => `${(v / TECHO) * 100}%`;
  return (
    <Enlace href={`/maquina/${m.id}`} className={`fila ${e}`}>
      <Semaforo estado={e} />
      <span className="quien"><motion.b layoutId={`nombre-${m.id}`}>{m.name}</motion.b><small>ciclo {i + 1}</small></span>
      <MotorSVG zonas={zonas} base="#9ba3a0" neutra="#b3bab7" className="mini-motor" />
      <span className="intervalo" aria-hidden="true">
        <i className="lim" style={{left: x(30)}} /><i className="lim" style={{left: x(60)}} />
        {!fin && <><i className="tramo" style={{left: x(u.p10[i]), right: `${100 - (u.p90[i] / TECHO) * 100}%`}} /><i className="centro" style={{left: x(u.p50[i])}} /></>}
      </span>
      <span className="queda">
        {fin ? <><b>0</b><small>fallo en el ciclo {m.life}</small></> : <><b><Cifra valor={u.p50[i]} formato={vida} /></b><small>entre {ent(u.p10[i])} y {ciclos(u.p90[i])}</small></>}
      </span>
      <ArrowRight size={18} className="flecha" aria-hidden="true" />
    </Enlace>
  );
}
