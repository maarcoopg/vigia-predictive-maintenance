import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {AnimatePresence, LayoutGroup, MotionConfig} from 'motion/react';
import {cargar, Contexto, indice, urgencia, type Planta} from './lib/datos';
import {reloj, useReloj} from './lib/replay';
import {leer, sinIdioma, useRuta, Enlace} from './lib/ruta';
import {pintaCabeza} from './lib/cabeza';
import {useIdioma} from './i18n';
import {ZONAS, type Zona} from './motor/perfil';
import {Barra, Cabecera, Pie} from './comp/ui';
import Escenario from './comp/Escenario';
import {PanelZona} from './comp/PanelZona';
import {TextoPlanta, VistaPlanta} from './vistas/Planta';
import {TextoMaquina, VistaMaquina, ejeX} from './vistas/Maquina';
import VistaAlarmas from './vistas/Alarmas';
import VistaComo from './vistas/Como';
import VistaAhorro from './vistas/Ahorro';
import {Guia, useGuia} from './comp/Guia';

export default function App() {
  const tx = useIdioma().tx.comun;
  const [planta, pon] = useState<Planta | null>(null), [fallo, ponFallo] = useState(false);
  const pide = useCallback(() => { ponFallo(false); cargar().then((p) => { reloj.iniciar(p.max); pon(p); }).catch(() => ponFallo(true)); }, []);
  useEffect(pide, [pide]);
  if (fallo) return (
    <main className="mensaje"><h1>{tx.falloTitulo}</h1><p>{tx.falloTexto}</p><button type="button" className="boton" onClick={pide}>{tx.reintentar}</button></main>
  );
  if (!planta) return <main className="mensaje" aria-busy="true"><p>{tx.cargando}</p></main>;
  return <Contexto.Provider value={planta}><MotionConfig reducedMotion="user"><Sala planta={planta} /></MotionConfig></Contexto.Provider>;
}

function Sala({planta}: {planta: Planta}) {
  const {idioma, tx} = useIdioma(), ruta = sinIdioma(useRuta()), vista = leer(ruta), {t, vuelta} = useReloj();
  const [zona, ponZona] = useState<Zona | null>(null), [explotado, explota] = useState(false), [real, ponReal] = useState(false);
  const [vistos, ponVistos] = useState<ReadonlySet<string>>(new Set());
  const [guia, ponGuia] = useGuia();
  const cierraGuia = useCallback(() => { ponGuia(false); document.querySelector<HTMLElement>('main h1')?.focus({preventScroll: true}); }, [ponGuia]);
  useEffect(() => ponVistos(new Set()), [vuelta]);

  // La lista se reordena cada 4 ciclos para que no baile mientras se lee, o al momento si cambia el orden de las que piden atención
  const exacto = [...planta.maquinas].sort((a, b) => urgencia(a, b, t)), tramo = Math.floor(t / 4);
  const firma = exacto.map((m) => [m, m.estados[indice(m, t)]] as const).filter(([, e]) => e !== 'normal').map(([m, e]) => m.name + e).join();
  // eslint-disable-next-line
  const orden = useMemo(() => [...planta.maquinas].sort((a, b) => urgencia(a, b, t)), [planta, tramo, firma]);
  const pedida = vista.nombre === 'maquina' ? planta.maquinas.find((m) => m.id === vista.id) : undefined;
  const perdida = vista.nombre === 'perdida' || (vista.nombre === 'maquina' && !pedida);
  const maquina = pedida ?? orden[0];
  const i = indice(maquina, t), ciclo = i + 1, fin = ciclo >= maquina.life;
  const zonas = useMemo(() => Object.fromEntries(ZONAS.map((z) => [z, maquina.datos.zones[z][i]])) as Record<Zona, number | null>, [maquina, i]);

  const modo = perdida || vista.nombre === 'alarmas' || vista.nombre === 'como' || vista.nombre === 'ahorro' ? 'oculto' : vista.nombre === 'maquina' ? 'maquina' : 'planta';
  useEffect(() => { ponZona(null); }, [ruta]);
  useEffect(() => {
    const t = tx.titulos;
    pintaCabeza(idioma, ruta, pedida ? pedida.name : vista.nombre === 'alarmas' ? t.alarmas : vista.nombre === 'como' ? t.como : vista.nombre === 'ahorro' ? t.ahorro : perdida ? t.perdida : null);
  }, [idioma, tx, ruta, pedida, vista.nombre, perdida]);
  const primera = useRef(true);
  useEffect(() => { // al cambiar de vista, el foco va a su título
    if (primera.current) { primera.current = false; return; }
    document.querySelector<HTMLElement>('main h1')?.focus({preventScroll: true});
  }, [ruta]);

  const pendientes = planta.eventos.filter((e) => e.t <= t && (e.prio === 'alta' || e.prio === 'media') && !vistos.has(e.id)).length;
  const cierra = useCallback(() => ponZona(null), []);
  const elige = useCallback((z: Zona | null) => ponZona(z), []);
  return (
    <LayoutGroup>
      <a className="saltar" href="#contenido" onClick={(e) => { e.preventDefault(); document.getElementById('contenido')?.focus(); }}>{tx.comun.saltar}</a>
      <Cabecera ruta={ruta} idioma={idioma} pendientes={pendientes} />
      <main id="contenido" tabIndex={-1} className={modo}>
        <Escenario clave={maquina.id} zonas={zonas} sel={zona} onSel={elige} explotado={explotado} onExplota={explota} regimen={fin ? 0.06 : 1} modo={modo} guia={guia && modo === 'planta'} extra={modo === 'planta' && <Guia visible={guia} onCierra={cierraGuia} />}
          panel={<AnimatePresence>{zona && modo !== 'oculto' && <PanelZona key={zona} zona={zona} maquina={maquina} ciclo={ciclo} xMax={ejeX(ciclo, maquina.life, real)} onCierra={cierra} />}</AnimatePresence>}>
          {modo === 'planta' && <TextoPlanta maquina={maquina} ciclo={ciclo} />}
          {modo === 'maquina' && <TextoMaquina maquina={maquina} ciclo={ciclo} orden={orden} real={real} />}
        </Escenario>
        {modo === 'planta' && <VistaPlanta orden={orden} t={t} />}
        {modo === 'maquina' && <VistaMaquina maquina={maquina} ciclo={ciclo} real={real} onReal={ponReal} onZona={(z) => { ponZona(z); scrollTo({top: 0, behavior: 'smooth'}); }} />}
        {vista.nombre === 'como' && <VistaComo />}
        {vista.nombre === 'ahorro' && <VistaAhorro />}
        {vista.nombre === 'alarmas' && <VistaAlarmas t={t} vistos={vistos} onVistos={ponVistos} real={real} onReal={ponReal} />}
        {perdida && <div className="mensaje"><h1 tabIndex={-1}>{tx.comun.perdidaTitulo}</h1><p>{tx.comun.perdidaTexto}</p><Enlace href="/" className="boton">{tx.comun.verPlanta}</Enlace></div>}
      </main>
      <Pie />
      <Barra motor={modo === 'maquina' ? {nombre: maquina.name, ciclo} : undefined} />
    </LayoutGroup>
  );
}
