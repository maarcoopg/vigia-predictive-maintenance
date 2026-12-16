import {ArrowRight} from 'lucide-react';
import {Enlace} from '../lib/ruta';
import {useIdioma} from '../i18n';

/** Error medio (MAE, en ciclos) en validación cruzada por motor. Mismas cifras que el README del proyecto. */
const MODELOS = [
  {id: 'calendario', fd001: 19.1, fd004: 27.0}, // solo mira la edad del motor
  {id: 'lineal', fd001: 12.7, fd004: 13.2}, // Ridge sobre los sensores
  {id: 'arboles', fd001: 8.6, fd004: 8.2}, // LightGBM sobre los sensores
  {id: 'red', fd001: 8.0, fd004: 7.7, propio: true}, // el modelo de esta web
] as const;
const CONJUNTOS = [{id: 'fd001', nombre: 'FD001'}, {id: 'fd004', nombre: 'FD004'}] as const;
const TOPE = 33;

function Barras() {
  const {tx: {como: tx}, f: {dec}} = useIdioma();
  return (
    <figure className="barras">
      <figcaption>{tx.barras}</figcaption>
      <div className="paneles">
        {CONJUNTOS.map((c) => (
          <div key={c.id} className="panel-barras">
            <h4>{c.nombre}<small>{tx.conjunto[c.id]}</small></h4>
            <ul>
              {MODELOS.map((m) => {
                const v = m[c.id];
                return (
                  <li key={m.id} className={'propio' in m ? 'propio' : undefined}>
                    <span className="quien-barra">{tx.modelo[m.id]}</span>
                    <span className="pista-barra"><i style={{width: `${(v / TOPE) * 100}%`}} /><b>{dec(v)}</b></span>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
      <div className="sr"><table>
        <caption>{tx.tabla}</caption>
        <thead><tr><th scope="col">{tx.colModelo}</th>{CONJUNTOS.map((c) => <th key={c.id} scope="col">{c.nombre}</th>)}</tr></thead>
        <tbody>{MODELOS.map((m) => <tr key={m.id}><th scope="row">{tx.modelo[m.id]}</th><td>{dec(m.fd001)}</td><td>{dec(m.fd004)}</td></tr>)}</tbody>
      </table></div>
    </figure>
  );
}

export default function VistaComo() {
  const tx = useIdioma().tx.como;
  return (
    <article className="hoja como">
      <header className="como-cabeza">
        <p className="antetitulo-hoja">{tx.antetitulo}</p>
        <h1 tabIndex={-1}>{tx.titulo}</h1>
        <p className="entrada">{tx.entrada}</p>
      </header>

      <section aria-labelledby="c-datos" className="bloque">
        <h2 id="c-datos"><span>1</span>{tx.datos}</h2>
        <div className="dos-col">
          <p>{tx.datos1}</p>
          <p>{tx.datos2}</p>
        </div>
      </section>

      <section aria-labelledby="c-piezas" className="bloque">
        <h2 id="c-piezas"><span>2</span>{tx.piezas}</h2>
        <ol className="piezas">
          {(['red', 'detector', 'colores'] as const).map((k) => (
            <li key={k}>
              <h3>{tx.pieza[k].titulo}</h3>
              <p className="para">{tx.pieza[k].para}</p>
              <p>{tx.pieza[k].texto}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="c-resultados" className="bloque">
        <h2 id="c-resultados"><span>3</span>{tx.resultados}</h2>
        <p className="intro-bloque">{tx.resultadosTexto}</p>
        <Barras />
        <ul className="hallazgos">
          <li>{tx.hallazgo1}</li>
          <li>{tx.hallazgo2}</li>
          <li>{tx.hallazgo3}</li>
        </ul>
        <p className="a-ahorro">
          {tx.cuantoAhorra} <Enlace href="/ahorro">{tx.verAhorro}<ArrowRight size={15} /></Enlace>
        </p>
      </section>

      <section aria-labelledby="c-limites" className="bloque">
        <h2 id="c-limites"><span>4</span>{tx.limites}</h2>
        <ul className="limites">
          <li>{tx.limite1}</li>
          <li>{tx.limite2}</li>
          <li>{tx.limite3}</li>
          <li>{tx.limite4}</li>
        </ul>
      </section>

      <p className="como-fin"><Enlace href="/" className="boton oscuro">{tx.volver}<ArrowRight size={17} /></Enlace></p>
    </article>
  );
}
