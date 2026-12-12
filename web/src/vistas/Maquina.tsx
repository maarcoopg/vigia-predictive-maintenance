import {useMemo} from 'react';
import {AnimatePresence, motion} from 'motion/react';
import {ArrowLeft, ChevronLeft, ChevronRight} from 'lucide-react';
import {Cifra, Interruptor, Semaforo} from '../comp/ui';
import {Ayuda} from '../comp/Ayuda';
import {fraseRiesgo, fraseVida} from '../lib/frases';
import {Grafica, type Linea} from '../comp/Grafica';
import {escala, SensorMini} from '../comp/PanelZona';
import {Enlace} from '../lib/ruta';
import {usePlanta, type Viva} from '../lib/datos';
import {ciclos, dec, ent, pct, sigmas, TECHO, vida} from '../lib/formato';
import {nivel, TEXTO_NIVEL} from '../lib/color';
import {NOMBRE, ZONAS, type Zona} from '../motor/perfil';

/** El eje crece con el replay para no delatar cuánto dura la serie; con la vida real a la vista llega al fallo. */
export const ejeX = (ciclo: number, life: number, real: boolean) => (real ? life : Math.max(100, Math.ceil((ciclo + 10) / 50) * 50));

export function TextoMaquina({maquina: m, ciclo, orden, real}: {maquina: Viva; ciclo: number; orden: Viva[]; real: boolean}) {
  const {maquinas} = usePlanta(), u = m.datos, i = ciclo - 1, e = m.estados[i], fin = e === 'fin';
  const k = maquinas.indexOf(m), n = maquinas.length, puesto = orden.indexOf(m) + 1;
  const ant = maquinas[(k + n - 1) % n], sig = maquinas[(k + 1) % n];
  return (
    <div className="ficha">
      <div className="migas">
        <Enlace href="/"><ArrowLeft size={16} />Planta</Enlace>
        <span><Enlace href={`/maquina/${ant.id}`} aria-label={`Máquina anterior, ${ant.name}`}><ChevronLeft size={18} /></Enlace>
          <Enlace href={`/maquina/${sig.id}`} aria-label={`Máquina siguiente, ${sig.name}`}><ChevronRight size={18} /></Enlace></span>
      </div>
      <h1 tabIndex={-1}><motion.span layoutId={`nombre-${m.id}`}>{m.name}</motion.span></h1>
      <p className="serie">Motor {m.unit} del conjunto {m.subset} · ciclo {ciclo}<Ayuda t="ciclo" /></p>
      <Semaforo estado={e} />
      <div className="gran">
        {fin ? <p className="cierre">El motor simulado ha llegado al fallo en el ciclo {m.life}. La serie termina aquí.</p> : <>
          <p className="numero"><Cifra valor={u.p50[i]} formato={vida} /></p>
          <p>ciclos de vida restante<Ayuda t="vida" /><span>entre {ent(u.p10[i])} y {ent(u.p90[i])}<Ayuda t="intervalo" /> · puesto {puesto} de {n} en urgencia</span></p>
          <p className="llano">{fraseVida(u.p50[i], u.p10[i], u.p90[i])}</p>
        </>}
        {real && !fin && <p className="verdad">Le quedan en realidad <b>{ciclos(u.rul[i])}</b></p>}
      </div>
    </div>
  );
}

const MARCAS = [1, 10, 100, 1000, 10000];

type Props = {maquina: Viva; ciclo: number; real: boolean; onReal: (v: boolean) => void; onZona: (z: Zona) => void};
export function VistaMaquina({maquina: m, ciclo, real, onReal, onZona}: Props) {
  const u = m.datos, i = ciclo - 1, {flota} = usePlanta(), xMax = ejeX(ciclo, m.life, real);
  const lineas = useMemo<Linea[]>(() => [{nombre: 'Estimación', y: u.p50, clase: 'estima'}, ...(real ? [{nombre: 'Vida real', y: u.rul, clase: 'real', hasta: m.life}] : [])], [u, real, m.life]);
  const banda = useMemo(() => ({nombre: 'Intervalo', lo: u.p10, hi: u.p90}), [u]);
  const score = useMemo<Linea[]>(() => [{nombre: 'Puntuación', y: u.score, clase: 'estima'}], [u]);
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
          <div><h2 id="t-vida">Vida restante estimada<Ayuda t="vida" claro /></h2><p className="resumen">Cuántos vuelos le quedan, según el modelo, en cada momento de la vida del motor. La franja es el margen de duda.</p></div>
          <Interruptor activo={real} onCambia={onReal}>Mostrar la vida real</Interruptor>
        </div>
        <div className="rejilla-dos">
          <div>
            <ul className="leyenda"><li><i className="estima" />Estimación central</li><li><i className="banda" />Intervalo del 10 al 90 %<Ayuda t="intervalo" claro /></li>{real && <li><i className="real" />Vida real</li>}</ul>
            <Grafica titulo="Vida restante estimada en ciclos" entrada={{x: m.startCycle, texto: `Entra en el replay, vuelo ${m.startCycle}`}} lineas={lineas} banda={banda} ciclo={ciclo} xMax={xMax} dom={[0, 140]} marcasY={[0, 30, 60, 90, 125]} alto={300} formato={ent} />
            <p className="eje-x">Ciclos de vuelo de la máquina</p>
          </div>
          <div className="lado">
            {riesgo != null && <Riesgo p={riesgo} p15={u.risk15?.[i]} p50={u.risk50?.[i]} />}
            <AnimatePresence initial={false} mode="popLayout">
              {real ? (
                <motion.div key="r" className="contraste" initial={{opacity: 0, y: 8}} animate={{opacity: 1, y: 0}} exit={{opacity: 0}} transition={{duration: 0.25, ease: [0.22, 1, 0.36, 1]}}>
                  <h3>¿Acierta el modelo?</h3>
                  {u.rul[i] >= TECHO ? (
                    <p>Quedan {ciclos(u.rul[i])} y el modelo no responde más de {TECHO}, así que aquí no se puede medir su error exacto. {u.p50[i] >= 115
                      ? 'Dice que queda mucha vida, y es cierto.' : `Estima ${ciclos(u.p50[i])}: avisa antes de lo necesario.`}</p>
                  ) : <>
                    <p>{Math.abs(error) < 5.5 ? `La estimación queda a ${Math.abs(error) < 1 ? 'menos de 1 ciclo' : ciclos(Math.abs(error))} de la vida real.`
                      : `La estimación se ${error > 0 ? 'pasa' : 'queda corta'} por ${ciclos(Math.abs(error))}. ${error > 0 ? 'Es el error que más importa: avisa más tarde de lo debido.' : 'Avisa antes de lo necesario.'}`}</p>
                    <p>{u.rul[i] >= u.p10[i] && u.rul[i] <= u.p90[i] ? 'La vida real cae dentro del intervalo.' : 'La vida real queda fuera del intervalo.'}</p>
                  </>}
                </motion.div>
              ) : (
                <motion.div key="s" className="contraste" initial={{opacity: 0}} animate={{opacity: 1}} exit={{opacity: 0}} transition={{duration: 0.2}}>
                  <h3>Cómo leerla</h3>
                  <p>La línea azul baja a medida que el motor se desgasta. En cada vuelo el modelo solo sabe lo ocurrido hasta entonces, y nunca vio este motor al entrenarse.</p>
                  <p>Con mucha vida por delante el modelo se queda en {TECHO}: un motor sano no da pistas para afinar más. Activa «Mostrar la vida real» para comprobar si acierta.</p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
        <details className="tabla">
          <summary>Ver los últimos ciclos en una tabla</summary>
          <table>
            <thead><tr><th scope="col">Ciclo</th><th scope="col">Bajo (10 %)</th><th scope="col">Estimación</th><th scope="col">Alto (90 %)</th><th scope="col">Anomalía</th>{real && <th scope="col">Vida real</th>}</tr></thead>
            <tbody>{ultimos.map((k) => <tr key={k}><th scope="row">{k + 1}</th><td>{ent(u.p10[k])}</td><td>{ent(u.p50[k])}</td><td>{ent(u.p90[k])}</td><td>{dec(u.score[k])}</td>{real && <td>{ent(u.rul[k])}</td>}</tr>)}</tbody>
          </table>
        </details>
      </section>

      <section className="tramo-grafico" aria-labelledby="t-anomalia">
        <div className="encabezado"><div><h2 id="t-anomalia">Puntuación de anomalía<Ayuda t="anomalia" claro /></h2><p className="resumen">Cuánto se parece el motor a uno recién estrenado. Si la línea cruza la raya del umbral y se queda encima, salta el aviso.</p></div></div>
        <div className="rejilla-dos">
          <div>
            <Grafica titulo="Puntuación de anomalía" lineas={score} ciclo={ciclo} xMax={xMax} dom={[1, techoS]} log marcasY={marcas} alto={220} formato={dec} sobreUmbral
              umbral={{y: u.threshold, texto: `Umbral ${ent(u.threshold)}`}} alerta={m.alertCycle ? {x: m.alertCycle, texto: `Alerta, ciclo ${m.alertCycle}`} : undefined} />
            <p className="eje-x">Ciclos de vuelo de la máquina. Escala vertical logarítmica</p>
          </div>
          <div className="lado">
            <div className="contraste">
              <h3>{alertado ? `Alerta activa desde el ciclo ${m.alertCycle}` : 'Sin alerta'}</h3>
              <p>{alertado ? 'Los sensores llevan al menos 5 vuelos seguidos lejos de los de un motor nuevo: algo ha cambiado y conviene revisarlo.' : 'Los sensores siguen pareciéndose a los de un motor nuevo, o solo se han alejado en picos sueltos.'}</p>
              <p>Avisa cuando la puntuación supera el umbral durante 5 vuelos seguidos. No dice cuánto queda: para eso está la estimación de vida.</p>
              {real && m.alertCycle && alertado && <p>Saltó con <b>{ciclos(u.rul[m.alertCycle - 1])}</b> de vida real por delante.</p>}
            </div>
          </div>
        </div>
      </section>

      <section className="tramo-grafico" aria-labelledby="t-sensores">
        <div className="encabezado"><div><h2 id="t-sensores">Sensores por zona</h2><p className="resumen">Cada gráfica es un sensor, en la misma escala: 0 es su valor habitual y cuanto más se aleja la línea, más raro es lo que mide. La cifra de cada zona es su sensor más desviado<Ayuda t="sigma" claro />.</p></div></div>
        <div className="zonas">
          {porZona.map(({z, claves}) => {
            const d = u.zones[z][i], n = nivel(d);
            return (
              <div key={z} className={`zona s${claves.length}`}>
                <h3><button type="button" onClick={() => onZona(z)}>{NOMBRE[z].largo}</button><span className={`marca-zona n${n}`}>{sigmas(d)}<span className="sr">, {TEXTO_NIVEL[n]}</span></span></h3>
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
  return (
    <div className="riesgo">
      <h3>Probabilidad de fallo en 30 ciclos<Ayuda t="riesgo" claro /></h3>
      <p className="valor"><Cifra valor={p * 100} formato={(v) => pct(v / 100)} /></p>
      <div className="escala" role="img" aria-label={`Probabilidad de fallo en los próximos 30 ciclos: ${pct(p)}`}>
        <i className="aguja" style={{transform: `translateX(${p * 100}%)`}}><b /></i>
        {[0, 25, 50, 75, 100].map((v) => <span key={v} style={{left: `${v}%`}}>{v}</span>)}
      </div>
      <p className="llano">{fraseRiesgo(p)}</p>
      {p15 != null && p50 != null && <p className="otros">En 15 ciclos, {pct(p15)}. En 50 ciclos, {pct(p50)}.</p>}
    </div>
  );
}
