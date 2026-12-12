import {useCallback, useEffect, useId, useRef, useState, type CSSProperties, type ReactNode} from 'react';
import {ArrowRight} from 'lucide-react';
import {Ayuda} from '../comp/Ayuda';
import {Cifra} from '../comp/ui';
import {Enlace} from '../lib/ruta';
import {ahorro, cargarCostes, filas, indiceDe, type Conjunto, type Costes, type Estrategia, type Punto} from '../lib/ahorro';

const NOMBRE: Record<Estrategia, string> = {
  correctivo: 'Volar hasta el fallo', calendario: 'Calendario', anomalias: 'Anomalías', predictivo: 'Predictivo', oraculo: 'Oráculo',
};
const EXPLICA: Record<Estrategia, {titulo: string; para: string; texto: string}> = {
  correctivo: {
    titulo: 'Correctivo', para: 'Volar hasta el fallo.',
    texto: 'No se toca el motor hasta que falla en servicio. Se aprovecha toda su vida, pero cada motor acaba en avería: es la referencia más cara.',
  },
  calendario: {
    titulo: 'Calendario', para: 'Retirar a una edad fija.',
    texto: 'Todos los motores se retiran al cumplir el mismo número de vuelos, elegido para gastar lo mínimo. Unos se retiran con mucha vida por delante y otros fallan antes de llegar.',
  },
  predictivo: {
    titulo: 'Predictivo', para: 'Retirar cuando el riesgo lo pide.',
    texto: 'La red neuronal vigila el riesgo de fallo de cada motor. Cuando pasa de un umbral, se programa la retirada con la antelación elegida. Si el aviso llega tarde, se paga el fallo.',
  },
  anomalias: {
    titulo: 'Anomalías', para: 'Retirar al primer aviso del detector.',
    texto: 'La misma regla, pero con el detector de anomalías, que sabe que algo ha cambiado y no cuánto queda. Unas veces avisa pronto y tira vida; otras, tarde.',
  },
  oraculo: {
    titulo: 'Oráculo', para: 'Imposible: sabe el futuro.',
    texto: 'Retira cada motor justo en su último vuelo seguro: ni un fallo ni un vuelo tirado. Ninguna estrategia real puede gastar menos; es el techo del ahorro.',
  },
};
const PLAZO: Record<number, string> = {15: '≈ 3 días', 30: '≈ 1 semana', 50: '≈ 10-12 días'};
const CONJUNTO: Record<Conjunto, string> = {FD004: 'difícil, 249 motores', FD001: 'sencillo, 100 motores'};

const nf = (d: number) => new Intl.NumberFormat('es-ES', {maximumFractionDigits: d});
const n0 = nf(0), n1 = nf(1);
const cociente = (r: number) => (r < 10 ? n1.format(r) : n0.format(r));
const porc = (v: number) => `${n0.format(Math.abs(v))}`;
const porc1 = (v: number) => `${n1.format(v * 100)} %`;
const millones = (v: number) => `${n1.format(v / 1e6)} M €`;
const comparativo = (v: number) => (v >= 0 ? 'menos' : 'más');

/** Ancho disponible de un contenedor, para dibujar el SVG a su tamaño real. */
function useAncho() {
  const ref = useRef<HTMLDivElement>(null), [w, pon] = useState(0);
  useEffect(() => {
    const o = new ResizeObserver(([e]) => pon(Math.round(e.contentRect.width)));
    o.observe(ref.current!);
    return () => o.disconnect();
  }, []);
  return [ref, w] as const;
}

export default function VistaAhorro() {
  const [datos, pon] = useState<Costes | null>(null), [fallo, ponFallo] = useState(false);
  const pide = useCallback(() => { ponFallo(false); cargarCostes().then(pon, () => ponFallo(true)); }, []);
  useEffect(pide, [pide]);
  return (
    <article className="hoja como ahorro">
      {datos ? <Simulador datos={datos} /> : (
        <header className="como-cabeza">
          <p className="antetitulo-hoja">Ahorro</p>
          <h1 tabIndex={-1}>Cuánto ahorra el mantenimiento predictivo</h1>
          {fallo
            ? <p className="entrada">No se han podido cargar los costes. <button type="button" className="boton oscuro" onClick={pide}>Reintentar</button></p>
            : <p className="entrada" aria-busy="true">Cargando la comparación de costes</p>}
        </header>
      )}
    </article>
  );
}

function Simulador({datos}: {datos: Costes}) {
  const {ratios, d: plazos, c_plan} = datos.config;
  const [i, ponI] = useState(() => indiceDe(ratios, datos.config.r_default));
  const [d, ponD] = useState(30), [conjunto, ponConjunto] = useState<Conjunto>('FD004');
  const serie = datos.subsets[conjunto][String(d)], punto = serie[i], r = punto.r;
  const e = punto.estrategias, coste = (k: Estrategia) => e[k].coste_por_vuelo_normalizado;
  const frenteFallo = ahorro(coste('predictivo'), coste('correctivo'));
  const frenteCalendario = ahorro(coste('predictivo'), coste('calendario'));
  const idR = useId(), i2 = indiceDe(ratios, 2), i5 = indiceDe(ratios, 5);
  const frase = `El predictivo gasta un ${porc(frenteFallo)} % ${comparativo(frenteFallo)} que volar hasta el fallo y un ${porc(frenteCalendario)} % ${comparativo(frenteCalendario)} que revisar por calendario.`;

  return (
    <>
      <header className="como-cabeza ahorro-cabeza">
        <p className="antetitulo-hoja">Ahorro · {conjunto}, {d} vuelos de antelación, fallo {cociente(r)} veces más caro</p>
        <h1 tabIndex={-1} className="titular">
          El predictivo gasta <em>un <Cifra valor={Math.abs(frenteFallo)} formato={porc} />&nbsp;% {comparativo(frenteFallo)}</em> que volar hasta el fallo
          y <em>un <Cifra valor={Math.abs(frenteCalendario)} formato={porc} />&nbsp;% {comparativo(frenteCalendario)}</em> que revisar por calendario
        </h1>
        <p className="sr" aria-live="polite">{frase}</p>
        <p className="fallos-servicio">
          Fallos en servicio: <b>{porc1(e.predictivo.tasa_fallos)}</b> de los motores con el predictivo, frente al <b>{porc1(e.calendario.tasa_fallos)}</b> con
          calendario y el {porc1(e.correctivo.tasa_fallos)} volando hasta el fallo.
        </p>
        <p className="aviso-costes">
          Los costes son supuestos ilustrativos basados en órdenes de magnitud publicados del sector, no datos de ninguna aerolínea ni
          empresa; los motores son simulados (NASA C-MAPSS) y el resultado depende sobre todo del cociente entre el coste de un fallo y
          el de una retirada planificada.
        </p>
      </header>

      <div className="ahorro-cuerpo">
        <section className="supuestos" aria-labelledby="a-supuestos">
          <h2 id="a-supuestos">Supuestos</h2>
          <div className="control">
            <div className="etiqueta">
              <label htmlFor={idR}>Un fallo cuesta <b>{cociente(r)}</b> veces una retirada planificada</label>
              <Ayuda t="cociente" claro />
            </div>
            <input id={idR} type="range" min={0} max={ratios.length - 1} step={1} value={i} onChange={(ev) => ponI(+ev.target.value)}
              aria-valuetext={`${cociente(r)} veces`} style={{'--p': `${(i / (ratios.length - 1)) * 100}%`} as CSSProperties} />
            <div className="extremos" aria-hidden="true"><span>{cociente(ratios[0])}</span><span>{cociente(ratios[ratios.length - 1])}</span></div>
            <div className="atajos">
              <button type="button" aria-pressed={i === i2} onClick={() => ponI(i2)}>Avión ≈ 2</button>
              <button type="button" aria-pressed={i === i5} onClick={() => ponI(i5)}>Planta ≈ 5</button>
            </div>
            <p className="euros">Retirada planificada ≈ {millones(c_plan)}, fallo ≈ {millones(c_plan * r)}</p>
          </div>
          <Elige leyenda={<>Antelación para organizar la retirada<Ayuda t="antelacion" claro /></>} nombre="plazo" valor={d} onCambia={ponD}
            opciones={plazos.map((v) => ({valor: v, texto: `${v} vuelos`, detalle: PLAZO[v]}))} />
          <Elige leyenda="Motores simulados" nombre="conjunto" valor={conjunto} onCambia={ponConjunto}
            opciones={(['FD004', 'FD001'] as const).map((c) => ({valor: c, texto: c, detalle: CONJUNTO[c]}))} />
        </section>

        <div className="resultados">
          <Comparacion punto={punto} />
          <Curva serie={serie} i={i} />
        </div>
      </div>

      <section aria-labelledby="a-estrategias" className="bloque">
        <h2 id="a-estrategias">Las cinco estrategias</h2>
        <p className="intro-bloque">
          Cada motor simulado vuela desde nuevo hasta su primera retirada o su fallo, y paga una sola intervención: una retirada planificada o
          un fallo en servicio. Se compara lo que cuesta cada vuelo útil, así que retirar demasiado pronto también sale caro: se paga lo mismo
          por menos vuelos.
        </p>
        <ol className="piezas cinco">
          {(['correctivo', 'calendario', 'predictivo', 'anomalias', 'oraculo'] as const).map((k) => (
            <li key={k} className={k}>
              <h3>{EXPLICA[k].titulo}</h3>
              <p className="para">{EXPLICA[k].para}</p>
              <p>{EXPLICA[k].texto}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="a-supuesto" className="bloque">
        <h2 id="a-supuesto">El supuesto que lo decide todo</h2>
        <div className="dos-col">
          <p>
            El <b>cociente</b> dice cuántas veces cuesta más un fallo en servicio que una retirada planificada. Si fallar fuera tan barato como
            planificar, daría igual esperar al fallo; cuanto más caro es fallar, más vale anticiparse. Para un motor de avión de pasillo único,
            una retirada planificada ronda los 2 M € y un fallo en servicio, unas dos veces más: de ahí el valor por defecto, 2. En una planta,
            donde una avería puede parar la línea entera, el cociente suele ser mayor.
          </p>
          <p>
            La <b>antelación</b> es el margen que hace falta para organizar la retirada: 30 vuelos son alrededor de una semana para un avión que
            vuela de 4 a 6 veces al día. Cuanto más margen se pide, antes tiene que avisar el modelo y más vida se tira. El umbral de aviso y la
            edad del calendario se eligen para cada supuesto con unos motores y se comprueban con otros distintos.
          </p>
        </div>
        <ul className="limites">
          <li>No se muestran euros por vuelo: los motores simulados fallan tras unos 200 vuelos y uno real dura más de 10.000, así que esa cifra saldría unas 50 veces más alta de lo real. Los porcentajes no dependen de esa escala.</li>
          <li>Los motores son <b>simulados</b> y los costes, supuestos. Sirve para comparar estrategias, no para presupuestar una flota.</li>
        </ul>
      </section>

      <p className="como-fin"><Enlace href="/como-funciona" className="boton oscuro">Cómo se calculan las predicciones<ArrowRight size={17} /></Enlace></p>
    </>
  );
}

function Elige<T extends string | number>({leyenda, nombre, valor, onCambia, opciones}: {
  leyenda: ReactNode; nombre: string; valor: T; onCambia: (v: T) => void; opciones: {valor: T; texto: string; detalle: string}[];
}) {
  return (
    <fieldset className="control">
      <legend className="etiqueta">{leyenda}</legend>
      <div className="segmentos">
        {opciones.map((o) => (
          <label key={o.valor}>
            <input type="radio" name={nombre} checked={o.valor === valor} onChange={() => onCambia(o.valor)} />
            <span>{o.texto}<small>{o.detalle}</small></span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Comparacion({punto}: {punto: Punto}) {
  const lista = filas(punto), tope = Math.max(...lista.map((f) => f.relativo));
  const base = punto.estrategias;
  return (
    <figure className="comparacion">
      <figcaption>
        <b>Coste de cada vuelo útil</b>, con el oráculo<Ayuda t="oraculo" claro /> = 100. Menos es mejor.
      </figcaption>
      <ul aria-hidden="true">
        {lista.map((f) => (
          <li key={f.clave} className={f.clave}>
            <span className="quien-barra">
              {NOMBRE[f.clave]}
              <small>{f.clave === 'oraculo' ? 'imposible: sabe el futuro, es el techo' : `fallan ${porc1(f.fallos)}`}</small>
            </span>
            <span className="pista-coste">
              <i className="fallo" style={{transform: `scaleX(${f.relativo / tope})`}} />
              <i className="plan" style={{transform: `scaleX(${(f.relativo * (1 - f.parteFallos)) / tope})`}} />
            </span>
            <b className="valor"><Cifra valor={f.relativo} formato={n0.format} /></b>
          </li>
        ))}
      </ul>
      <p className="leyenda-coste" aria-hidden="true"><i className="plan" />Retiradas planificadas<i className="fallo" />Fallos en servicio</p>
      <div className="sr"><table>
        <caption>Comparación de estrategias en el escenario elegido</caption>
        <thead><tr><th scope="col">Estrategia</th><th scope="col">Coste relativo, oráculo = 100</th><th scope="col">Ahorro frente a volar hasta el fallo</th>
          <th scope="col">Ahorro frente a calendario</th><th scope="col">Motores que fallan en servicio</th><th scope="col">Vuelos tirados de media</th></tr></thead>
        <tbody>{lista.map((f) => (
          <tr key={f.clave}><th scope="row">{NOMBRE[f.clave]}{f.clave === 'oraculo' ? ' (imposible, es el techo)' : ''}</th><td>{n0.format(f.relativo)}</td>
            <td>{n1.format(ahorro(base[f.clave].coste_por_vuelo_normalizado, base.correctivo.coste_por_vuelo_normalizado))} %</td>
            <td>{n1.format(ahorro(base[f.clave].coste_por_vuelo_normalizado, base.calendario.coste_por_vuelo_normalizado))} %</td>
            <td>{porc1(f.fallos)}</td><td>{n1.format(f.tirados)}</td></tr>
        ))}</tbody>
      </table></div>
    </figure>
  );
}

const MARCAS_X = [1.5, 2, 5, 10, 20, 50, 100];
function Curva({serie, i}: {serie: Punto[]; i: number}) {
  const [ref, w] = useAncho(), alto = 210, M = {t: 14, r: 14, b: 28, l: 40};
  const c = (p: Punto, k: 'correctivo' | 'calendario') => ahorro(p.estrategias.predictivo.coste_por_vuelo_normalizado, p.estrategias[k].coste_por_vuelo_normalizado);
  const lineas = [
    {clave: 'correctivo' as const, nombre: 'Frente a volar hasta el fallo'},
    {clave: 'calendario' as const, nombre: 'Frente a calendario'},
  ];
  const lo = Math.log10(serie[0].r), hi = Math.log10(serie[serie.length - 1].r);
  const minY = Math.min(0, ...serie.flatMap((p) => lineas.map((l) => c(p, l.clave))));
  const X = (r: number) => M.l + ((Math.log10(r) - lo) / (hi - lo)) * (w - M.l - M.r);
  const Y = (v: number) => M.t + (1 - (v - minY) / (100 - minY)) * (alto - M.t - M.b);
  const traza = (k: 'correctivo' | 'calendario') => serie.map((p, j) => `${j ? 'L' : 'M'}${X(p.r).toFixed(1)},${Y(c(p, k)).toFixed(1)}`).join('');
  const actual = serie[i];
  return (
    <figure className="curva">
      <figcaption>
        <b>Ahorro del predictivo según el cociente.</b> Por encima de 0, gasta menos.{' '}
        {minY >= 0 ? `Gana en todos los cocientes probados, de ${cociente(serie[0].r)} a ${cociente(serie[serie.length - 1].r)}.` : 'Hay cocientes en los que no compensa.'}
      </figcaption>
      <div ref={ref} className="lienzo-curva" aria-hidden="true">
        {w > 0 && (
          <svg width={w} height={alto}>
            {[0, 25, 50, 75, 100].map((v) => (
              <g key={v} className={v === 0 ? 'cero' : 'guia'}>
                <line x1={M.l} x2={w - M.r} y1={Y(v)} y2={Y(v)} />
                <text x={M.l - 8} y={Y(v) + 4} textAnchor="end">{v} %</text>
              </g>
            ))}
            {MARCAS_X.filter((r) => r !== 1.5 || w > 480).map((r) => <text key={r} className="eje" x={X(r)} y={alto - 8} textAnchor="middle">{cociente(r)}</text>)}
            <line className="ahora" x1={X(actual.r)} x2={X(actual.r)} y1={M.t - 6} y2={alto - M.b} />
            {lineas.map((l) => <path key={l.clave} className={`linea ${l.clave}`} d={traza(l.clave)} />)}
            {lineas.map((l) => <circle key={l.clave} className={`punto ${l.clave}`} cx={X(actual.r)} cy={Y(c(actual, l.clave))} r={4.5} />)}
          </svg>
        )}
      </div>
      <p className="leyenda-curva" aria-hidden="true">
        {lineas.map((l) => <span key={l.clave} className={l.clave}><i />{l.nombre}: <b>{n0.format(c(actual, l.clave))} %</b></span>)}
        <span className="eje-nombre">Eje horizontal: cuántas veces cuesta más un fallo (escala logarítmica)</span>
      </p>
      <div className="sr"><table>
        <caption>Ahorro del predictivo según el cociente de costes</caption>
        <thead><tr><th scope="col">Un fallo cuesta (veces una retirada)</th><th scope="col">Ahorro frente a volar hasta el fallo</th><th scope="col">Ahorro frente a calendario</th></tr></thead>
        <tbody>{serie.map((p) => <tr key={p.r}><th scope="row">{cociente(p.r)}</th><td>{n1.format(c(p, 'correctivo'))} %</td><td>{n1.format(c(p, 'calendario'))} %</td></tr>)}</tbody>
      </table></div>
    </figure>
  );
}
