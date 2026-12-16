import {useMemo} from 'react';
import {AnimatePresence, motion} from 'motion/react';
import {ArrowLeft, ChevronLeft, ChevronRight} from 'lucide-react';
import {Cifra, Interruptor, Semaforo} from '../comp/ui';
import {Ayuda} from '../comp/Ayuda';
import {useIdioma} from '../i18n';
import {Grafica, type Linea} from '../comp/Grafica';
import {escala, SensorMini} from '../comp/PanelZona';
import {Enlace} from '../lib/ruta';
import {usePlanta, type Viva} from '../lib/datos';
import {TECHO} from '../lib/formato';
import {nivel} from '../lib/color';
import {ZONAS, type Zona} from '../motor/perfil';

/** El eje crece con el replay para no delatar cuánto dura la serie; con la vida real a la vista llega al fallo. */
export const ejeX = (ciclo: number, life: number, real: boolean) => (real ? life : Math.max(100, Math.ceil((ciclo + 10) / 50) * 50));

export function TextoMaquina({maquina: m, ciclo, orden, real}: {maquina: Viva; ciclo: number; orden: Viva[]; real: boolean}) {
  const {tx: {maquina: tx, frases, planta}, f: {ciclos, ent, vida}} = useIdioma();
  const {maquinas} = usePlanta(), u = m.datos, i = ciclo - 1, e = m.estados[i], fin = e === 'fin';
  const k = maquinas.indexOf(m), n = maquinas.length, puesto = orden.indexOf(m) + 1;
  const ant = maquinas[(k + n - 1) % n], sig = maquinas[(k + 1) % n];
  return (
    <div className="ficha">
      <div className="migas">
        <Enlace href="/"><ArrowLeft size={16} />{tx.volver}</Enlace>
        <span><Enlace href={`/maquina/${ant.id}`} aria-label={tx.anterior(ant.name)}><ChevronLeft size={18} /></Enlace>
          <Enlace href={`/maquina/${sig.id}`} aria-label={tx.siguiente(sig.name)}><ChevronRight size={18} /></Enlace></span>
      </div>
      <h1 tabIndex={-1}><motion.span layoutId={`nombre-${m.id}`}>{m.name}</motion.span></h1>
      <p className="serie">{tx.serie(m.unit, m.subset, ciclo)}<Ayuda t="ciclo" /></p>
      <Semaforo estado={e} />
      <div className="gran">
        {fin ? <p className="cierre">{tx.cierre(m.life)}</p> : <>
          <p className="numero"><Cifra valor={u.p50[i]} formato={vida} /></p>
          <p>{tx.resta}<Ayuda t="vida" /><span>{planta.entre(ent(u.p10[i]), ent(u.p90[i]))}<Ayuda t="intervalo" />{tx.puesto(puesto, n)}</span></p>
          <p className="llano">{u.p50[i] >= 120 ? frases.vidaMucha : frases.vida(ent(u.p50[i]), ent(u.p10[i]), ent(u.p90[i]))}</p>
        </>}
        {real && !fin && <p className="verdad">{tx.enRealidad} <b>{ciclos(u.rul[i])}</b></p>}
      </div>
    </div>
  );
}

const MARCAS = [1, 10, 100, 1000, 10000];

type Props = {maquina: Viva; ciclo: number; real: boolean; onReal: (v: boolean) => void; onZona: (z: Zona) => void};
export function VistaMaquina({maquina: m, ciclo, real, onReal, onZona}: Props) {
  const {tx: {maquina: tx, zona: nombres, nivel: niveles, comun}, f: {ciclos, dec, ent, sigmas}} = useIdioma();
  const u = m.datos, i = ciclo - 1, {flota} = usePlanta(), xMax = ejeX(ciclo, m.life, real);
  const lineas = useMemo<Linea[]>(() => [{nombre: tx.estimacion, y: u.p50, clase: 'estima'}, ...(real ? [{nombre: tx.vidaReal, y: u.rul, clase: 'real', hasta: m.life}] : [])], [u, real, m.life, tx]);
  const banda = useMemo(() => ({nombre: tx.intervalo, lo: u.p10, hi: u.p90}), [u, tx]);
  const score = useMemo<Linea[]>(() => [{nombre: tx.puntuacion, y: u.score, clase: 'estima'}], [u, tx]);
  const pico = useMemo(() => { let x = 0; for (let k = 0; k < ciclo; k++) x = Math.max(x, u.score[k] ?? 0); return x; }, [u, ciclo]);
  const techoS = Math.max(100, pico * 1.3), marcas = useMemo(() => MARCAS.filter((v) => v <= techoS), [techoS]);
  const alertado = !!m.alertCycle && m.alertCycle <= ciclo, riesgo = u.risk30?.[i];
  const error = u.p50[i] - u.rul[i];
  const ultimos = Array.from({length: Math.min(10, ciclo)}, (_, k) => ciclo - 1 - k);
  const porZona = useMemo(() => ZONAS.map((z) => ({z, claves: Object.keys(flota.sensors).filter((k) => flota.sensors[k].zone === z && u.sensors[k])})).filter((g) => g.claves.length), [flota, u]);
  const dom = escala(porZona.flatMap((g) => g.claves.map((k) => u.sensors[k])), ciclo);

  return (
    <div className="hoja">
      <section className="tramo-grafico" aria-labelledby="t-vida">
        <div className="encabezado">
          <div><h2 id="t-vida">{tx.vidaTitulo}<Ayuda t="vida" claro /></h2><p className="resumen">{tx.vidaResumen}</p></div>
          <Interruptor activo={real} onCambia={onReal}>{comun.mostrarReal}</Interruptor>
        </div>
        <div className="rejilla-dos">
          <div>
            <ul className="leyenda"><li><i className="estima" />{tx.leyendaCentral}</li><li><i className="banda" />{tx.leyendaIntervalo}<Ayuda t="intervalo" claro /></li>{real && <li><i className="real" />{tx.vidaReal}</li>}</ul>
            <Grafica titulo={tx.graficaVida} entrada={{x: m.startCycle, texto: tx.entra(m.startCycle)}} lineas={lineas} banda={banda} ciclo={ciclo} xMax={xMax} dom={[0, 140]} marcasY={[0, 30, 60, 90, 125]} alto={300} formato={ent} />
            <p className="eje-x">{tx.ejeX}</p>
          </div>
          <div className="lado">
            {riesgo != null && <Riesgo p={riesgo} p15={u.risk15?.[i]} p50={u.risk50?.[i]} />}
            <AnimatePresence initial={false} mode="popLayout">
              {real ? (
                <motion.div key="r" className="contraste" initial={{opacity: 0, y: 8}} animate={{opacity: 1, y: 0}} exit={{opacity: 0}} transition={{duration: 0.25, ease: [0.22, 1, 0.36, 1]}}>
                  <h3>{tx.acierta}</h3>
                  {u.rul[i] >= TECHO ? (
                    <p>{tx.sobreTecho(ciclos(u.rul[i]), TECHO)} {u.p50[i] >= 115
                      ? tx.techoBien : tx.techoPronto(ciclos(u.p50[i]))}</p>
                  ) : <>
                    <p>{Math.abs(error) < 1 ? tx.errorMinimo : (Math.abs(error) < 5.5 ? tx.errorCerca : error > 0 ? tx.errorTarde : tx.errorPronto)(ciclos(Math.abs(error)))}</p>
                    <p>{u.rul[i] >= u.p10[i] && u.rul[i] <= u.p90[i] ? tx.dentro : tx.fuera}</p>
                  </>}
                </motion.div>
              ) : (
                <motion.div key="s" className="contraste" initial={{opacity: 0}} animate={{opacity: 1}} exit={{opacity: 0}} transition={{duration: 0.2}}>
                  <h3>{tx.leerla}</h3>
                  <p>{tx.leer1}</p>
                  <p>{tx.leer2(TECHO)}</p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
        <details className="tabla">
          <summary>{tx.tabla}</summary>
          <table>
            <thead><tr><th scope="col">{tx.col.ciclo}</th><th scope="col">{tx.col.bajo}</th><th scope="col">{tx.estimacion}</th><th scope="col">{tx.col.alto}</th><th scope="col">{tx.col.anomalia}</th>{real && <th scope="col">{tx.vidaReal}</th>}</tr></thead>
            <tbody>{ultimos.map((k) => <tr key={k}><th scope="row">{k + 1}</th><td>{ent(u.p10[k])}</td><td>{ent(u.p50[k])}</td><td>{ent(u.p90[k])}</td><td>{dec(u.score[k])}</td>{real && <td>{ent(u.rul[k])}</td>}</tr>)}</tbody>
          </table>
        </details>
      </section>

      <section className="tramo-grafico" aria-labelledby="t-anomalia">
        <div className="encabezado"><div><h2 id="t-anomalia">{tx.anomaliaTitulo}<Ayuda t="anomalia" claro /></h2><p className="resumen">{tx.anomaliaResumen}</p></div></div>
        <div className="rejilla-dos">
          <div>
            <Grafica titulo={tx.anomaliaTitulo} lineas={score} ciclo={ciclo} xMax={xMax} dom={[1, techoS]} log marcasY={marcas} alto={220} formato={dec} sobreUmbral
              umbral={{y: u.threshold, texto: tx.umbral(ent(u.threshold))}} alerta={m.alertCycle ? {x: m.alertCycle, texto: tx.alerta(m.alertCycle)} : undefined} />
            <p className="eje-x">{tx.ejeXLog}</p>
          </div>
          <div className="lado">
            <div className="contraste">
              <h3>{alertado ? tx.alertaDesde(m.alertCycle!) : tx.sinAlerta}</h3>
              <p>{alertado ? tx.conAlertaTexto : tx.sinAlertaTexto}</p>
              <p>{tx.alertaNota}</p>
              {real && m.alertCycle && alertado && <p>{tx.salto(ciclos(u.rul[m.alertCycle - 1]))}</p>}
            </div>
          </div>
        </div>
      </section>

      <section className="tramo-grafico" aria-labelledby="t-sensores">
        <div className="encabezado"><div><h2 id="t-sensores">{tx.sensoresTitulo}</h2><p className="resumen">{tx.sensoresResumen}<Ayuda t="sigma" claro />.</p></div></div>
        <div className="zonas">
          {porZona.map(({z, claves}) => {
            const d = u.zones[z][i], n = nivel(d);
            return (
              <div key={z} className={`zona s${claves.length}`}>
                <h3><button type="button" onClick={() => onZona(z)}>{nombres[z].largo}</button><span className={`marca-zona n${n}`}>{sigmas(d)}<span className="sr">, {niveles[n]}</span></span></h3>
                <ul>{claves.map((k) => <SensorMini key={k} maquina={m} clave={k} ciclo={ciclo} dom={dom} xMax={xMax} />)}</ul>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

function Riesgo({p, p15, p50}: {p: number; p15?: number; p50?: number}) {
  const {tx: {maquina: tx, frases}, f: {pct}} = useIdioma(), de100 = Math.round(p * 100);
  return (
    <div className="riesgo">
      <h3>{tx.riesgoTitulo}<Ayuda t="riesgo" claro /></h3>
      <p className="valor"><Cifra valor={p * 100} formato={(v) => pct(v / 100)} /></p>
      <div className="escala" role="img" aria-label={tx.riesgoLeido(pct(p))}>
        <i className="aguja" style={{transform: `translateX(${p * 100}%)`}}><b /></i>
        {[0, 25, 50, 75, 100].map((v) => <span key={v} style={{left: `${v}%`}}>{v}</span>)}
      </div>
      <p className="llano">{p < 0.01 ? frases.riesgoNulo : p > 0.99 ? frases.riesgoTotal : frases.riesgo(de100)}</p>
      {p15 != null && p50 != null && <p className="otros">{tx.riesgoOtros(pct(p15), pct(p50))}</p>}
    </div>
  );
}
