import {useMemo, useState} from 'react';
import {AnimatePresence, motion, useReducedMotion} from 'motion/react';
import {Check, CheckCheck} from 'lucide-react';
import {Forma, Interruptor} from '../comp/ui';
import {usePlanta} from '../lib/datos';
import {PRIORIDAD, type Prioridad} from '../lib/estado';
import {ciclos} from '../lib/formato';
import {Enlace} from '../lib/ruta';

const FILTROS: {id: 'todas' | Prioridad; texto: string}[] = [{id: 'todas', texto: 'Todas'}, {id: 'alta', texto: 'Alta'}, {id: 'media', texto: 'Media'}, {id: 'baja', texto: 'Baja'}, {id: 'fin', texto: 'Fin de serie'}];
type Props = {t: number; vistos: ReadonlySet<string>; onVistos: (s: ReadonlySet<string>) => void; real: boolean; onReal: (v: boolean) => void};

export default function VistaAlarmas({t, vistos, onVistos, real, onReal}: Props) {
  const {eventos, maquinas} = usePlanta(), quieto = useReducedMotion();
  const [filtro, ponFiltro] = useState<'todas' | Prioridad>('todas'), [maq, ponMaq] = useState('');
  const pasados = useMemo(() => eventos.filter((e) => e.t <= t).reverse(), [eventos, t]);
  const lista = pasados.filter((e) => (filtro === 'todas' || e.prio === filtro) && (!maq || e.maquina === maq));
  const reconoce = (ids: string[]) => onVistos(new Set([...vistos, ...ids]));
  const exige = (p: Prioridad) => p === 'alta' || p === 'media';
  const sinVer = lista.filter((e) => exige(e.prio) && !vistos.has(e.id));
  return (
    <div className="hoja alarmas">
      <div className="encabezado">
        <div><h1 tabIndex={-1}>Registro de alarmas</h1>
          <p className="resumen">{pasados.length} avisos hasta el ciclo {t} del replay. El registro se completa a medida que avanza.</p></div>
        <Interruptor activo={real} onCambia={onReal}>Mostrar la vida real</Interruptor>
      </div>
      <div className="filtros">
        <div className="ordenar" role="radiogroup" aria-label="Filtrar por prioridad">
          {FILTROS.map((f) => <button key={f.id} type="button" role="radio" aria-checked={filtro === f.id} onClick={() => ponFiltro(f.id)}>
            {f.texto} <small>{f.id === 'todas' ? pasados.length : pasados.filter((e) => e.prio === f.id).length}</small></button>)}
        </div>
        <label>Máquina <select value={maq} onChange={(e) => ponMaq(e.target.value)}><option value="">Todas</option>{maquinas.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
        <button type="button" className="boton claro" disabled={!sinVer.length} onClick={() => reconoce(sinVer.map((e) => e.id))}><CheckCheck size={17} />Reconocer {sinVer.length || ''} pendientes</button>
      </div>
      {lista.length === 0 ? <p className="vacio">Todavía no hay avisos de este tipo. Deja correr el replay o cambia el filtro.</p> : (
        <ul className="registro">
          <AnimatePresence initial={false}>
            {lista.map((e) => {
              const pend = exige(e.prio) && !vistos.has(e.id);
              return (
                <motion.li key={e.id} className={`${e.prio}${pend ? ' pendiente' : ''}`} layout={quieto ? false : 'position'}
                  initial={{opacity: 0}} animate={{opacity: 1}} exit={{opacity: 0}} transition={{duration: 0.3, ease: [0.22, 1, 0.36, 1]}}>
                  <span className="prio"><Forma tipo={e.prio} />{PRIORIDAD[e.prio]}</span>
                  <span className="cuando">{e.t === 0 ? 'Al iniciar' : `+${e.t}`}</span>
                  <Enlace href={`/maquina/${e.maquina}`} className="maq">{e.nombre}<small>ciclo {e.ciclo}</small></Enlace>
                  <span className="que"><b>{e.texto}</b><small>{e.detalle}</small></span>
                  <span className="real">{real && e.prio !== 'fin' && <>quedaban <b>{ciclos(e.queda)}</b></>}</span>
                  <span className="accion">{exige(e.prio) && (pend
                    ? <button type="button" onClick={() => reconoce([e.id])} aria-label={`Reconocer: ${e.texto}, ${e.nombre}`}><Check size={16} />Reconocer</button>
                    : <span className="hecho"><Check size={15} />Reconocida</span>)}</span>
                </motion.li>
              );
            })}
          </AnimatePresence>
        </ul>
      )}
      <p className="nota">Los avisos de zona indican sensores desviados, no una pieza averiada. Los que ya estaban activos al arrancar el replay figuran como «Al iniciar». Los reconocimientos se borran al reiniciar.</p>
    </div>
  );
}
