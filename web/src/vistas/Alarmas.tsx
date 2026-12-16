import {useMemo, useState} from 'react';
import {AnimatePresence, motion, useReducedMotion} from 'motion/react';
import {Check, CheckCheck} from 'lucide-react';
import {Forma, Interruptor} from '../comp/ui';
import {Ayuda} from '../comp/Ayuda';
import {usePlanta} from '../lib/datos';
import type {Evento, Prioridad} from '../lib/estado';
import {useIdioma} from '../i18n';
import {Enlace} from '../lib/ruta';

const FILTROS = ['todas', 'alta', 'media', 'baja', 'fin'] as const;
type Props = {t: number; vistos: ReadonlySet<string>; onVistos: (s: ReadonlySet<string>) => void; real: boolean; onReal: (v: boolean) => void};

export default function VistaAlarmas({t, vistos, onVistos, real, onReal}: Props) {
  const {tx: {alarmas: tx, evento, zona, prioridad, comun}, f: {ciclos}} = useIdioma();
  const texto = (e: Evento) => evento[e.clase].texto + (e.zona ? `: ${zona[e.zona].largo.toLowerCase()}` : '');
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
        <div><h1 tabIndex={-1}>{tx.titulo}</h1>
          <p className="resumen">{tx.resumen(pasados.length, t, <Ayuda t="anomalia" claro />)}</p></div>
        <Interruptor activo={real} onCambia={onReal}>{comun.mostrarReal}</Interruptor>
      </div>
      <div className="filtros">
        <div className="ordenar" role="radiogroup" aria-label={tx.filtrar}>
          {FILTROS.map((f) => <button key={f} type="button" role="radio" aria-checked={filtro === f} onClick={() => ponFiltro(f)}>
            {tx.filtro[f]} <small>{f === 'todas' ? pasados.length : pasados.filter((e) => e.prio === f).length}</small></button>)}
        </div>
        <label>{tx.maquina} <select value={maq} onChange={(e) => ponMaq(e.target.value)}><option value="">{tx.todasMaquinas}</option>{maquinas.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
        <button type="button" className="boton claro" disabled={!sinVer.length} onClick={() => reconoce(sinVer.map((e) => e.id))}><CheckCheck size={17} />{tx.reconocerVarias(sinVer.length)}</button>
      </div>
      {lista.length === 0 ? <p className="vacio">{tx.vacio}</p> : (
        <ul className="registro">
          <AnimatePresence initial={false}>
            {lista.map((e) => {
              const pend = exige(e.prio) && !vistos.has(e.id);
              return (
                <motion.li key={e.id} className={`${e.prio}${pend ? ' pendiente' : ''}`} layout={quieto ? false : 'position'}
                  initial={{opacity: 0}} animate={{opacity: 1}} exit={{opacity: 0}} transition={{duration: 0.3, ease: [0.22, 1, 0.36, 1]}}>
                  <span className="prio"><Forma tipo={e.prio} />{prioridad[e.prio]}</span>
                  <span className="cuando">{e.t === 0 ? tx.alIniciar : `+${e.t}`}</span>
                  <Enlace href={`/maquina/${e.maquina}`} className="maq">{e.nombre}<small>{tx.ciclo(e.ciclo)}</small></Enlace>
                  <span className="que"><b>{texto(e)}</b><small>{evento[e.clase].detalle}</small></span>
                  <span className="real">{real && e.prio !== 'fin' && tx.quedaban(ciclos(e.queda))}</span>
                  <span className="accion">{exige(e.prio) && (pend
                    ? <button type="button" onClick={() => reconoce([e.id])} aria-label={tx.reconocerUna(texto(e), e.nombre)}><Check size={16} />{tx.reconocer}</button>
                    : <span className="hecho"><Check size={15} />{tx.reconocida}</span>)}</span>
                </motion.li>
              );
            })}
          </AnimatePresence>
        </ul>
      )}
      <p className="nota">{tx.nota}</p>
    </div>
  );
}
