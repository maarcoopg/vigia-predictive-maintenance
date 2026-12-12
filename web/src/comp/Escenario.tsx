import {useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode} from 'react';
import {Layers, Minimize2} from 'lucide-react';
import type {Ancla, Encuadre, EscenaMotor} from '../motor/Escena';
import MotorSVG from '../motor/MotorSVG';
import {NOMBRE, ZONAS, type Zona} from '../motor/perfil';
import {nivel, TEXTO_NIVEL} from '../lib/color';
import {sigmas} from '../lib/formato';
import {Ayuda} from './Ayuda';

type Props = {
  clave: string; zonas: Record<Zona, number | null>; sel: Zona | null; onSel: (z: Zona | null) => void;
  explotado: boolean; onExplota: (v: boolean) => void; regimen: number; modo: 'planta' | 'maquina' | 'oculto';
  panel: ReactNode; children: ReactNode;
  /** La guía de inicio ocupa la columna derecha en escritorio: el motor se aparta. */
  guia?: boolean; extra?: ReactNode;
};
const hayWebGL = () => { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } };

/** Motor, rótulos con su línea de referencia y el hueco para el texto de cada vista. */
export default function Escenario(p: Props) {
  const caja = useRef<HTMLDivElement>(null), texto = useRef<HTMLDivElement>(null), lienzo = useRef<HTMLDivElement>(null);
  const escena = useRef<EscenaMotor | null>(null), lineas = useRef<SVGSVGElement>(null);
  const botones = useRef<Partial<Record<Zona, HTMLButtonElement | null>>>({});
  const [quieto, ponQuieto] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  const [motor, ponMotor] = useState<'espera' | '3d' | 'svg'>('espera');
  const [listo, ponListo] = useState(false);
  const [svgTop, ponSvgTop] = useState({left: 0, top: 0, width: 0, height: 0});
  const {sel, modo, explotado, onSel} = p;
  const elige = useRef(onSel), actual = useRef(sel); elige.current = onSel; actual.current = sel;

  useEffect(() => {
    const m = matchMedia('(prefers-reduced-motion: reduce)'), f = () => ponQuieto(m.matches);
    m.addEventListener('change', f); return () => m.removeEventListener('change', f);
  }, []);

  // Hueco libre para el motor según lo que ocupan el texto y el panel
  const encuadre = useCallback((): Encuadre => {
    const c = caja.current!, w = c.clientWidth, h = c.clientHeight, t = texto.current?.offsetHeight ?? 0;
    if (w >= 1000) {
      const izq = actual.current && modo === 'planta' ? 36 : modo === 'planta' ? Math.min(430, w * 0.3) : 330;
      const der = actual.current ? 430 : p.guia && modo === 'planta' ? 380 : 30;
      return {x: izq, y: 66, w: w - izq - der, h: h - 66 - 124};
    }
    const arriba = Math.min(t + 64, h * 0.62);
    return {x: 10, y: arriba, w: w - 20, h: h - arriba - 118};
  }, [modo, p.guia]);
  const reencuadra = useCallback(() => {
    if (!caja.current || !caja.current.clientWidth) return;
    const e = encuadre();
    escena.current?.encuadrar(e);
    ponSvgTop({left: e.x, top: e.y, width: e.w, height: e.h});
  }, [encuadre]);
  useLayoutEffect(() => {
    reencuadra();
    const o = new ResizeObserver(reencuadra);
    o.observe(caja.current!); if (texto.current) o.observe(texto.current);
    return () => o.disconnect();
  }, [reencuadra, sel]);

  const pintaLineas = useCallback((a: Ancla[]) => {
    const s = lineas.current, c = caja.current;
    if (!s || !c || c.clientWidth < 1000) return;
    for (const {zona, x, y} of a) {
      const b = botones.current[zona], g = s.querySelector<SVGGElement>(`[data-z="${zona}"]`);
      if (!b || !g) continue;
      const bx = b.offsetLeft + (b.offsetParent as HTMLElement).offsetLeft + 12, by = (b.offsetParent as HTMLElement).offsetTop + b.offsetTop;
      const codo = Math.max(y + 8, by - 26);
      g.firstElementChild!.setAttribute('d', `M${bx},${by - 2}V${codo.toFixed(1)}L${x.toFixed(1)},${y.toFixed(1)}`);
      const p = g.lastElementChild!; p.setAttribute('cx', x.toFixed(1)); p.setAttribute('cy', y.toFixed(1));
    }
  }, []);

  // El 3D se descarga aparte, cuando la página ya está pintada
  useEffect(() => {
    if (quieto || !hayWebGL()) { ponMotor('svg'); ponListo(true); return; }
    let vivo = true, e: EscenaMotor | null = null;
    ponListo(false);
    const arranca = () => import('../motor/Escena').then(({EscenaMotor: E}) => {
      if (!vivo) return;
      e = new E(lienzo.current!, {
        movil: matchMedia('(pointer: coarse)').matches || innerWidth < 800,
        onSobre: () => {}, onElige: (z) => elige.current(z === actual.current ? null : z), onAnclas: pintaLineas, onListo: () => ponListo(true),
      });
      escena.current = e; ponMotor('3d'); reencuadra();
      if (import.meta.env.DEV) (window as unknown as {motor: EscenaMotor}).motor = e;
    }).catch(() => { if (vivo) { ponMotor('svg'); ponListo(true); } });
    const id = setTimeout(arranca, 60);
    return () => { vivo = false; clearTimeout(id); e?.destruir(); escena.current = null; };
    // eslint-disable-next-line
  }, [quieto]);

  useEffect(() => { escena.current?.desviacion(p.zonas); }, [p.zonas, motor]);
  useEffect(() => { escena.current?.explotar(explotado); }, [explotado, motor]);
  useEffect(() => { escena.current?.elegir(sel); reencuadra(); }, [sel, motor, reencuadra]);
  useEffect(() => { escena.current?.regimen(p.regimen); }, [p.regimen, motor]);
  const previa = useRef(p.clave);
  useEffect(() => { if (previa.current !== p.clave) { previa.current = p.clave; escena.current?.rearmar(); } }, [p.clave]);

  return (
    <section className={`escenario ${modo}${sel ? ' con-panel' : ''}${p.guia ? ' con-guia' : ''}${listo ? ' listo' : ''}`} hidden={modo === 'oculto'} aria-label="Motor en corte">
      <div className="celda" ref={caja}>
        <div ref={lienzo} className="lienzo" />
        {motor === 'svg' && <div className="plano" style={svgTop}><MotorSVG zonas={p.zonas} base="#8b9491" neutra="#5c6462" detalle explotado={explotado} sel={sel} onElige={(z) => onSel(z === sel ? null : z)} titulo="Sección del motor por zonas" /></div>}
        {motor === 'espera' && <p className="cargando">Preparando el motor</p>}
        {motor === '3d' && (
          <svg className="referencias" ref={lineas} aria-hidden="true">
            {ZONAS.map((z) => <g key={z} data-z={z} className={`n${nivel(p.zonas[z])}${sel === z ? ' sel' : ''}`}><path /><circle r="3" /></g>)}
          </svg>
        )}
        <div ref={texto} className="texto">{p.children}</div>
        <button type="button" className="separa" onClick={() => p.onExplota(!explotado)} aria-pressed={explotado}>
          {explotado ? <Minimize2 size={16} /> : <Layers size={16} />}{explotado ? 'Volver a montar' : 'Separar módulos'}
        </button>
        <p className="rotulos-titulo">Desviación de los sensores por zona<Ayuda t="sigma" /></p>
        <div className="rotulos" role="group" aria-label="Zonas del motor">
          {ZONAS.map((z) => {
            const n = nivel(p.zonas[z]);
            return (
              <button key={z} type="button" ref={(b) => { botones.current[z] = b; }} className={`rotulo n${n}`} aria-pressed={sel === z}
                onClick={() => onSel(sel === z ? null : z)} onPointerEnter={(e) => e.pointerType === 'mouse' && escena.current?.realzar(z)}
                onPointerLeave={() => escena.current?.realzar(null)} onFocus={() => escena.current?.realzar(z)} onBlur={() => escena.current?.realzar(null)}>
                <span>{NOMBRE[z].corto}</span><b>{sigmas(p.zonas[z])}</b><span className="sr">, {TEXTO_NIVEL[n]}</span>
              </button>
            );
          })}
        </div>
      </div>
      {p.extra}
      {p.panel}
    </section>
  );
}
