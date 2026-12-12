import {ArrowRight} from 'lucide-react';
import {Enlace} from '../lib/ruta';

/** Error medio (MAE, en ciclos) en validación cruzada por motor. Mismas cifras que el README del proyecto. */
const MODELOS = [
  {nombre: 'Calendario', detalle: 'Solo mira la edad del motor', fd001: 19.1, fd004: 27.0},
  {nombre: 'Regresión lineal', detalle: 'Ridge sobre los sensores', fd001: 12.7, fd004: 13.2},
  {nombre: 'Árboles de decisión', detalle: 'LightGBM sobre los sensores', fd001: 8.6, fd004: 8.2},
  {nombre: 'Red de supervivencia', detalle: 'El modelo de esta web', fd001: 8.0, fd004: 7.7, propio: true},
];
const CONJUNTOS = [
  {id: 'fd001', nombre: 'FD001', detalle: '100 motores, una sola condición de vuelo y un modo de fallo'},
  {id: 'fd004', nombre: 'FD004', detalle: '249 motores, seis condiciones de vuelo y dos modos de fallo'},
] as const;
const TOPE = 33;
const num = (v: number) => v.toLocaleString('es-ES', {minimumFractionDigits: 1, maximumFractionDigits: 1});

function Barras() {
  return (
    <figure className="barras">
      <figcaption>Error medio al estimar la vida restante, en ciclos. <b>Menos es mejor.</b></figcaption>
      <div className="paneles">
        {CONJUNTOS.map((c) => (
          <div key={c.id} className="panel-barras">
            <h4>{c.nombre}<small>{c.detalle}</small></h4>
            <ul>
              {MODELOS.map((m) => {
                const v = m[c.id];
                return (
                  <li key={m.nombre} className={m.propio ? 'propio' : undefined}>
                    <span className="quien-barra">{m.nombre}</span>
                    <span className="pista-barra"><i style={{width: `${(v / TOPE) * 100}%`}} /><b>{num(v)}</b></span>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
      <div className="sr"><table>
        <caption>Error medio en ciclos por modelo y conjunto de datos</caption>
        <thead><tr><th scope="col">Modelo</th>{CONJUNTOS.map((c) => <th key={c.id} scope="col">{c.nombre}</th>)}</tr></thead>
        <tbody>{MODELOS.map((m) => <tr key={m.nombre}><th scope="row">{m.nombre}</th><td>{num(m.fd001)}</td><td>{num(m.fd004)}</td></tr>)}</tbody>
      </table></div>
    </figure>
  );
}

export default function VistaComo() {
  return (
    <article className="hoja como">
      <header className="como-cabeza">
        <p className="antetitulo-hoja">Cómo funciona</p>
        <h1 tabIndex={-1}>Una pregunta: cuándo va a fallar este motor, y con cuánta seguridad</h1>
        <p className="entrada">
          Vigía es una demostración de mantenimiento predictivo: en vez de revisar los motores por calendario, se lee lo que dicen sus
          sensores para anticipar el fallo y programar la parada a tiempo. Esta página explica de dónde salen los números, cómo se han
          comprobado y qué no se puede concluir de ellos.
        </p>
      </header>

      <section aria-labelledby="c-datos" className="bloque">
        <h2 id="c-datos"><span>1</span>Los datos</h2>
        <div className="dos-col">
          <p>
            Los motores no son reales: salen de <b>C-MAPSS</b>, un simulador de la NASA que hace funcionar motores turbofán de avión desde
            nuevos hasta que fallan. En cada <b>ciclo</b>, que equivale a un vuelo, se registran 21 sensores: temperaturas, presiones,
            velocidades de giro y caudales.
          </p>
          <p>
            Se usan dos conjuntos: <b>FD001</b>, el sencillo (100 motores, una sola condición de vuelo), y <b>FD004</b>, el difícil (249 motores,
            seis condiciones de vuelo y dos formas distintas de fallar). La web reproduce en acelerado 12 de esos motores, elegidos por una
            regla fija que incluye también aquellos en los que el modelo se equivoca más.
          </p>
        </div>
      </section>

      <section aria-labelledby="c-piezas" className="bloque">
        <h2 id="c-piezas"><span>2</span>Tres piezas</h2>
        <ol className="piezas">
          <li>
            <h3>Red neuronal de supervivencia</h3>
            <p className="para">Da la vida restante y el riesgo de fallo.</p>
            <p>
              Mira los últimos 30 vuelos de los sensores y, en lugar de un único número, calcula la probabilidad de que el motor falle en
              cada tramo del futuro. De esa curva salen la vida restante, su margen de duda (el intervalo del 10 al 90 %) y la
              probabilidad de fallo en 15, 30 y 50 vuelos.
            </p>
          </li>
          <li>
            <h3>Detector de anomalías</h3>
            <p className="para">Avisa cuando el motor deja de parecer nuevo.</p>
            <p>
              Funciona aparte: compara todos los sensores con los de motores recién estrenados y avisa si se alejan durante 5 vuelos
              seguidos, para que un pico suelto no dispare la alarma. No estima cuánto queda ni qué pieza falla.
            </p>
          </li>
          <li>
            <h3>Colores por zona</h3>
            <p className="para">Señala dónde mirar en el motor.</p>
            <p>
              Cada sensor pertenece a una zona del motor (fan, compresores, cámara de combustión, turbinas). La zona toma el color de su
              sensor más desviado: gris si está dentro de lo normal, ámbar desde 3 σ y rojo desde 4,5 σ. Indica qué zona ha cambiado,
              no qué pieza está rota.
            </p>
          </li>
        </ol>
      </section>

      <section aria-labelledby="c-resultados" className="bloque">
        <h2 id="c-resultados"><span>3</span>Resultados</h2>
        <p className="intro-bloque">
          Todas las cifras se han medido con motores que el modelo no vio al entrenarse. El punto de partida es el mantenimiento por
          calendario, que solo tiene en cuenta la edad del motor; la red neuronal reduce su error a menos de la mitad en FD001 y a menos
          de un tercio en FD004.
        </p>
        <Barras />
        <ul className="hallazgos">
          <li>
            <b>Frente a los árboles de decisión, empate técnico.</b> La red se equivoca de media medio ciclo menos, pero sus errores grandes
            son algo peores, y en el riesgo a 30 ciclos no hay una diferencia concluyente. Lo que aporta es un único modelo coherente
            que da vida restante, intervalo y riesgo a la vez.
          </li>
          <li>
            <b>Sus porcentajes significan lo que dicen.</b> Cuando la red da un riesgo de alrededor del 80 %, el motor falla en ese plazo
            alrededor del 80 % de las veces. Es lo que se llama un modelo calibrado.
          </li>
          <li>
            <b>El detector avisa antes del fallo en 99 de 100 motores (FD001) y en 249 de 249 (FD004)</b>, con una antelación típica
            (mediana) de 41 y 59 ciclos. En FD001, un tercio de esos avisos llega con menos de 20 ciclos de margen.
          </li>
        </ul>
        <p className="a-ahorro">
          <b>¿Y cuánto ahorra?</b> Traducidos a costes, los avisos se comparan con volar hasta el fallo y con revisar por calendario, con
          supuestos que se pueden cambiar. <Enlace href="/ahorro">Ver el ahorro<ArrowRight size={15} /></Enlace>
        </p>
      </section>

      <section aria-labelledby="c-limites" className="bloque">
        <h2 id="c-limites"><span>4</span>Límites</h2>
        <ul className="limites">
          <li>Los datos son <b>simulados</b>. Ninguna lectura procede de un motor en servicio.</li>
          <li>Todo se ha validado con motores que el modelo no vio, y el conjunto de prueba oficial de la NASA se usó una sola vez, al final, con las predicciones congeladas antes de ver las respuestas. En ese examen LightGBM quedó algo por delante de la red.</li>
          <li>No es un criterio de mantenimiento real. En una flota de verdad la mayoría de los motores se revisan antes de averiarse y habría que volver a calibrar el modelo.</li>
          <li>El ahorro se calcula con costes supuestos, no con datos de ninguna aerolínea ni empresa: depende sobre todo de cuánto más cuesta un fallo que una retirada planificada.</li>
        </ul>
      </section>

      <p className="como-fin"><Enlace href="/" className="boton oscuro">Volver a la planta<ArrowRight size={17} /></Enlace></p>
    </article>
  );
}
