import {useCallback, useEffect, useId, useRef, useState, type CSSProperties, type ReactNode} from 'react';
import {ArrowRight} from 'lucide-react';
import {Ayuda} from '../comp/Ayuda';
import {Cifra} from '../comp/ui';
import {Enlace} from '../lib/ruta';
import {useIdioma} from '../i18n';
import type {Formato} from '../lib/formato';
import {ahorro, cargarCostes, filas, indiceDe, type Conjunto, type Costes, type Estrategia, type Punto} from '../lib/ahorro';


const cociente = (f: Formato, r: number) => (r < 10 ? f.hasta1(r) : f.entero(r));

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
  const {ahorro: tx, comun} = useIdioma().tx;
  const [datos, pon] = useState<Costes | null>(null), [fallo, ponFallo] = useState(false);
  const pide = useCallback(() => { ponFallo(false); cargarCostes().then(pon, () => ponFallo(true)); }, []);
  useEffect(pide, [pide]);
  return (
    <article className="hoja como ahorro">
      {datos ? <Simulador datos={datos} /> : (
        <header className="como-cabeza">
          <p className="antetitulo-hoja">{tx.antetitulo}</p>
          <h1 tabIndex={-1}>{tx.titulo}</h1>
          {fallo
            ? <p className="entrada">{tx.fallo} <button type="button" className="boton oscuro" onClick={pide}>{comun.reintentar}</button></p>
            : <p className="entrada" aria-busy="true">{tx.cargando}</p>}
        </header>
      )}
    </article>
  );
}

function Simulador({datos}: {datos: Costes}) {
  const {tx: {ahorro: tx}, f} = useIdioma();
  const {ratios, d: plazos, c_plan} = datos.config;
  const [i, ponI] = useState(() => indiceDe(ratios, datos.config.r_default));
  const [d, ponD] = useState(30), [conjunto, ponConjunto] = useState<Conjunto>('FD004');
  const serie = datos.subsets[conjunto][String(d)], punto = serie[i], r = punto.r;
  const e = punto.estrategias, coste = (k: Estrategia) => e[k].coste_por_vuelo_normalizado;
  const frenteFallo = ahorro(coste('predictivo'), coste('correctivo'));
  const frenteCalendario = ahorro(coste('predictivo'), coste('calendario'));
  const idR = useId(), i2 = indiceDe(ratios, 2), i5 = indiceDe(ratios, 5);
  const rf = cociente(f, r), masMenos = (v: number) => (v >= 0 ? tx.menos : tx.mas), abs = Math.abs;

  return (
    <>
      <header className="como-cabeza ahorro-cabeza">
        <p className="antetitulo-hoja">{tx.escenario(conjunto, d, rf)}</p>
        <h1 tabIndex={-1} className="titular">
          {tx.titular(<Cifra valor={abs(frenteFallo)} formato={f.entero} />, masMenos(frenteFallo), <Cifra valor={abs(frenteCalendario)} formato={f.entero} />, masMenos(frenteCalendario))}
        </h1>
        <p className="sr" aria-live="polite">{tx.frase(f.entero(abs(frenteFallo)), masMenos(frenteFallo), f.entero(abs(frenteCalendario)), masMenos(frenteCalendario))}</p>
        <p className="fallos-servicio">
          {tx.fallos(f.tasa(e.predictivo.tasa_fallos), f.tasa(e.calendario.tasa_fallos), f.tasa(e.correctivo.tasa_fallos))}
        </p>
        <p className="aviso-costes">{tx.aviso}</p>
      </header>

      <div className="ahorro-cuerpo">
        <section className="supuestos" aria-labelledby="a-supuestos">
          <h2 id="a-supuestos">{tx.supuestos}</h2>
          <div className="control">
            <div className="etiqueta">
              <label htmlFor={idR}>{tx.cuesta(rf)}</label>
              <Ayuda t="cociente" claro />
            </div>
            <input id={idR} type="range" min={0} max={ratios.length - 1} step={1} value={i} onChange={(ev) => ponI(+ev.target.value)}
              aria-valuetext={tx.veces(rf)} style={{'--p': `${(i / (ratios.length - 1)) * 100}%`} as CSSProperties} />
            <div className="extremos" aria-hidden="true"><span>{cociente(f, ratios[0])}</span><span>{cociente(f, ratios[ratios.length - 1])}</span></div>
            <div className="atajos">
              <button type="button" aria-pressed={i === i2} onClick={() => ponI(i2)}>{tx.avion}</button>
              <button type="button" aria-pressed={i === i5} onClick={() => ponI(i5)}>{tx.planta}</button>
            </div>
            <p className="euros">{tx.euros(f.millones(c_plan), f.millones(c_plan * r))}</p>
          </div>
          <Elige leyenda={<>{tx.antelacion}<Ayuda t="antelacion" claro /></>} nombre="plazo" valor={d} onCambia={ponD}
            opciones={plazos.map((v) => ({valor: v, texto: tx.vuelos(v), detalle: tx.plazo(v)}))} />
          <Elige leyenda={tx.motores} nombre="conjunto" valor={conjunto} onCambia={ponConjunto}
            opciones={(['FD004', 'FD001'] as const).map((c) => ({valor: c, texto: c, detalle: tx.conjunto[c]}))} />
        </section>

        <div className="resultados">
          <Comparacion punto={punto} />
          <Curva serie={serie} i={i} />
        </div>
      </div>

      <section aria-labelledby="a-estrategias" className="bloque">
        <h2 id="a-estrategias">{tx.estrategias}</h2>
        <p className="intro-bloque">{tx.estrategiasTexto}</p>
        <ol className="piezas cinco">
          {(['correctivo', 'calendario', 'predictivo', 'anomalias', 'oraculo'] as const).map((k) => (
            <li key={k} className={k}>
              <h3>{tx.explica[k].titulo}</h3>
              <p className="para">{tx.explica[k].para}</p>
              <p>{tx.explica[k].texto}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="a-supuesto" className="bloque">
        <h2 id="a-supuesto">{tx.decide}</h2>
        <div className="dos-col">
          <p>{tx.decide1}</p>
          <p>{tx.decide2}</p>
        </div>
        <ul className="limites">
          <li>{tx.limite1}</li>
          <li>{tx.limite2}</li>
        </ul>
      </section>

      <p className="como-fin"><Enlace href="/como-funciona" className="boton oscuro">{tx.comoSeCalcula}<ArrowRight size={17} /></Enlace></p>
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
  const {tx: {ahorro: tx}, f: fmt} = useIdioma();
  const lista = filas(punto), tope = Math.max(...lista.map((f) => f.relativo));
  const base = punto.estrategias;
  return (
    <figure className="comparacion">
      <figcaption>
        {tx.coste(<Ayuda t="oraculo" claro />)}
      </figcaption>
      <ul aria-hidden="true">
        {lista.map((f) => (
          <li key={f.clave} className={f.clave}>
            <span className="quien-barra">
              {tx.nombre[f.clave]}
              <small>{f.clave === 'oraculo' ? tx.oraculoNota : tx.fallan(fmt.tasa(f.fallos))}</small>
            </span>
            <span className="pista-coste">
              <i className="fallo" style={{transform: `scaleX(${f.relativo / tope})`}} />
              <i className="plan" style={{transform: `scaleX(${(f.relativo * (1 - f.parteFallos)) / tope})`}} />
            </span>
            <b className="valor"><Cifra valor={f.relativo} formato={fmt.entero} /></b>
          </li>
        ))}
      </ul>
      <p className="leyenda-coste" aria-hidden="true"><i className="plan" />{tx.planificadas}<i className="fallo" />{tx.enServicio}</p>
      <div className="sr"><table>
        <caption>{tx.tabla.titulo}</caption>
        <thead><tr><th scope="col">{tx.tabla.estrategia}</th><th scope="col">{tx.tabla.coste}</th><th scope="col">{tx.frenteFallo}</th>
          <th scope="col">{tx.frenteCalendario}</th><th scope="col">{tx.tabla.fallan}</th><th scope="col">{tx.tabla.tirados}</th></tr></thead>
        <tbody>{lista.map((f) => (
          <tr key={f.clave}><th scope="row">{tx.nombre[f.clave]}{f.clave === 'oraculo' ? tx.tabla.oraculo : ''}</th><td>{fmt.entero(f.relativo)}</td>
            <td>{fmt.porciento(fmt.hasta1(ahorro(base[f.clave].coste_por_vuelo_normalizado, base.correctivo.coste_por_vuelo_normalizado)))}</td>
            <td>{fmt.porciento(fmt.hasta1(ahorro(base[f.clave].coste_por_vuelo_normalizado, base.calendario.coste_por_vuelo_normalizado)))}</td>
            <td>{fmt.tasa(f.fallos)}</td><td>{fmt.hasta1(f.tirados)}</td></tr>
        ))}</tbody>
      </table></div>
    </figure>
  );
}

const MARCAS_X = [1.5, 2, 5, 10, 20, 50, 100];
function Curva({serie, i}: {serie: Punto[]; i: number}) {
  const {tx: {ahorro: tx}, f} = useIdioma();
  const [ref, w] = useAncho(), alto = 210, M = {t: 14, r: 14, b: 28, l: 40};
  const c = (p: Punto, k: 'correctivo' | 'calendario') => ahorro(p.estrategias.predictivo.coste_por_vuelo_normalizado, p.estrategias[k].coste_por_vuelo_normalizado);
  const lineas = (['correctivo', 'calendario'] as const).map((clave) => ({clave, nombre: tx.curva[clave]}));
  const lo = Math.log10(serie[0].r), hi = Math.log10(serie[serie.length - 1].r);
  const minY = Math.min(0, ...serie.flatMap((p) => lineas.map((l) => c(p, l.clave))));
  const X = (r: number) => M.l + ((Math.log10(r) - lo) / (hi - lo)) * (w - M.l - M.r);
  const Y = (v: number) => M.t + (1 - (v - minY) / (100 - minY)) * (alto - M.t - M.b);
  const traza = (k: 'correctivo' | 'calendario') => serie.map((p, j) => `${j ? 'L' : 'M'}${X(p.r).toFixed(1)},${Y(c(p, k)).toFixed(1)}`).join('');
  const actual = serie[i];
  return (
    <figure className="curva">
      <figcaption>
        {tx.curva.pie}{' '}
        {minY >= 0 ? tx.curva.gana(cociente(f, serie[0].r), cociente(f, serie[serie.length - 1].r)) : tx.curva.noSiempre}
      </figcaption>
      <div ref={ref} className="lienzo-curva" aria-hidden="true">
        {w > 0 && (
          <svg width={w} height={alto}>
            {[0, 25, 50, 75, 100].map((v) => (
              <g key={v} className={v === 0 ? 'cero' : 'guia'}>
                <line x1={M.l} x2={w - M.r} y1={Y(v)} y2={Y(v)} />
                <text x={M.l - 8} y={Y(v) + 4} textAnchor="end">{f.porciento(v)}</text>
              </g>
            ))}
            {MARCAS_X.filter((r) => r !== 1.5 || w > 480).map((r) => <text key={r} className="eje" x={X(r)} y={alto - 8} textAnchor="middle">{cociente(f, r)}</text>)}
            <line className="ahora" x1={X(actual.r)} x2={X(actual.r)} y1={M.t - 6} y2={alto - M.b} />
            {lineas.map((l) => <path key={l.clave} className={`linea ${l.clave}`} d={traza(l.clave)} />)}
            {lineas.map((l) => <circle key={l.clave} className={`punto ${l.clave}`} cx={X(actual.r)} cy={Y(c(actual, l.clave))} r={4.5} />)}
          </svg>
        )}
      </div>
      <p className="leyenda-curva" aria-hidden="true">
        {lineas.map((l) => <span key={l.clave} className={l.clave}><i />{l.nombre}: <b>{f.porciento(f.entero(c(actual, l.clave)))}</b></span>)}
        <span className="eje-nombre">{tx.curva.eje}</span>
      </p>
      <div className="sr"><table>
        <caption>{tx.curva.tabla}</caption>
        <thead><tr><th scope="col">{tx.curva.cuesta}</th><th scope="col">{tx.frenteFallo}</th><th scope="col">{tx.frenteCalendario}</th></tr></thead>
        <tbody>{serie.map((p) => <tr key={p.r}><th scope="row">{cociente(f, p.r)}</th><td>{f.porciento(f.hasta1(c(p, 'correctivo')))}</td><td>{f.porciento(f.hasta1(c(p, 'calendario')))}</td></tr>)}</tbody>
      </table></div>
    </figure>
  );
}
