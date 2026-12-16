import {memo, useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent} from 'react';
import type {Serie} from '../lib/tipos';
import {useIdioma} from '../i18n';

export type Linea = {nombre: string; y: Serie; clase: string; hasta?: number};
type Props = {
  titulo: string; lineas: Linea[]; banda?: {nombre: string; lo: number[]; hi: number[]};
  /** Último ciclo visible (desde 1). El futuro no se pinta: todavía no ha ocurrido. */
  ciclo: number; xMax: number; dom: [number, number]; marcasY: number[]; alto: number;
  umbral?: {y: number; texto: string}; entrada?: {x: number; texto: string}; alerta?: {x: number; texto: string}; sobreUmbral?: boolean;
  /** Escala logarítmica en el eje vertical; el dominio tiene que ser positivo. */
  log?: boolean;
  formato: (v: number | null | undefined) => string; mini?: boolean;
};

function useAncho() {
  const ref = useRef<HTMLDivElement>(null), [w, pon] = useState(0);
  useEffect(() => {
    const o = new ResizeObserver(([e]) => pon(Math.round(e.contentRect.width)));
    o.observe(ref.current!);
    return () => o.disconnect();
  }, []);
  return [ref, w] as const;
}

function pasoX(max: number, w: number) {
  const n = Math.max(2, Math.floor(w / 84));
  return [10, 20, 25, 50, 100, 200].find((p) => max / p <= n) ?? 200;
}

/** Gráfica de series por ciclo, con cursor al pasar el ratón, al tocar y con las flechas. */
export const Grafica = memo(function Grafica(p: Props) {
  const {tx, f: {ent}} = useIdioma();
  const [ref, w] = useAncho(), [foco, ponFoco] = useState<number | null>(null), id = useId();
  const M = p.mini ? {t: 6, r: 4, b: 4, l: 4} : {t: 14, r: 14, b: 26, l: 38};
  const X = (c: number) => M.l + ((c - 1) / Math.max(1, p.xMax - 1)) * (w - M.l - M.r);
  const e = (v: number) => (p.log ? Math.log10(Math.max(v, p.dom[0])) : v), [y0, y1] = p.dom.map(e);
  const Y = (v: number) => M.t + (1 - (e(v) - y0) / (y1 - y0)) * (p.alto - M.t - M.b);
  const traza = (s: Serie, n: number) => {
    let d = '', abierto = false;
    for (let i = 0; i < Math.min(n, s.length); i++) {
      const v = s[i];
      if (v == null) { abierto = false; continue; }
      d += `${abierto ? 'L' : 'M'}${X(i + 1).toFixed(1)},${Y(v).toFixed(1)}`; abierto = true;
    }
    return d;
  };
  const {ciclo, banda} = p;
  const dBanda = useMemo(() => {
    if (!banda || !w) return '';
    const ida = banda.hi.slice(0, ciclo).map((v, i) => `${X(i + 1).toFixed(1)},${Y(v).toFixed(1)}`);
    const vuelta = banda.lo.slice(0, ciclo).map((v, i) => `${X(i + 1).toFixed(1)},${Y(v).toFixed(1)}`).reverse();
    return `M${ida.join('L')}L${vuelta.join('L')}Z`;
    // eslint-disable-next-line
  }, [banda, ciclo, w, p.xMax, p.dom[1], p.alto]);

  const mueve = (e: PointerEvent<SVGSVGElement>) => {
    const x = e.clientX - e.currentTarget.getBoundingClientRect().left;
    const c = Math.round(1 + ((x - M.l) / (w - M.l - M.r)) * (p.xMax - 1));
    ponFoco(Math.min(ciclo, Math.max(1, c)));
  };
  const tecla = (e: KeyboardEvent) => {
    const d = {ArrowLeft: -1, ArrowRight: 1, PageDown: -10, PageUp: 10}[e.key];
    if (d) { e.preventDefault(); ponFoco((f) => Math.min(ciclo, Math.max(1, (f ?? ciclo) + d))); }
    if (e.key === 'Escape') ponFoco(null);
  };
  const c = foco == null ? null : Math.min(foco, ciclo), px = c == null ? 0 : X(c);
  const ult = (l: Linea) => l.y[ciclo - 1];
  const paso = pasoX(p.xMax, w);
  const resumen = `${p.titulo}. ${tx.grafica.ciclo(ciclo)}: ${p.lineas.map((l) => `${l.nombre} ${p.formato(ult(l))}`).join(', ')}.`;

  return (
    <div ref={ref} className={`grafica${p.mini ? ' mini' : ''}`} style={{height: p.alto}}>
      {w > 0 && (
        <svg width={w} height={p.alto} role="img" aria-label={resumen} tabIndex={0} onPointerMove={mueve} onPointerDown={mueve}
          onPointerLeave={() => ponFoco(null)} onKeyDown={tecla} onBlur={() => ponFoco(null)}>
          <defs>
            <clipPath id={`${id}c`}><rect x={M.l} y={M.t - 4} width={Math.max(0, w - M.l - M.r + 2)} height={p.alto - M.t - M.b + 5} /></clipPath>
            {p.umbral && <clipPath id={`${id}u`}><rect x={M.l} y={0} width={w} height={Math.max(0, Y(p.umbral.y))} /></clipPath>}
          </defs>
          {p.marcasY.map((v) => (
            <g key={v}>
              <line x1={M.l} x2={w - M.r} y1={Y(v)} y2={Y(v)} className={v === (p.log ? p.dom[0] : 0) ? 'base' : 'rejilla'} />
              {!p.mini && <text x={M.l - 8} y={Y(v) + 4} textAnchor="end">{ent(v)}</text>}
            </g>
          ))}
          {!p.mini && Array.from({length: Math.floor(p.xMax / paso) + 1}, (_, i) => i * paso || 1).map((v) => (
            <text key={v} x={X(v)} y={p.alto - 7} textAnchor={v === 1 ? 'start' : 'middle'}>{v}</text>
          ))}
          <g clipPath={`url(#${id}c)`}>
            {dBanda && <path d={dBanda} className="banda" />}
            {p.lineas.map((l) => <path key={l.nombre} d={traza(l.y, l.hasta ?? ciclo)} className={`linea ${l.clase}`} />)}
            {p.umbral && p.sobreUmbral && <g clipPath={`url(#${id}u)`}><path d={traza(p.lineas[0].y, ciclo)} className="linea excede" /></g>}
          </g>
          {p.umbral && (
            <g className="umbral">
              <line x1={M.l} x2={w - M.r} y1={Y(p.umbral.y)} y2={Y(p.umbral.y)} />
              <text x={M.l + 6} y={Y(p.umbral.y) - 6}>{p.umbral.texto}</text>
            </g>
          )}
          {p.entrada && p.entrada.x > 1 && p.entrada.x <= ciclo && (
            <g className="entrada">
              <line x1={X(p.entrada.x)} x2={X(p.entrada.x)} y1={M.t} y2={p.alto - M.b} />
              <text x={X(p.entrada.x) + 6} y={p.alto - M.b - 8}>{p.entrada.texto}</text>
            </g>
          )}
          {p.alerta && p.alerta.x <= ciclo && (
            <g className="alerta">
              <line x1={X(p.alerta.x)} x2={X(p.alerta.x)} y1={M.t + 10} y2={p.alto - M.b} />
              <path d={`M${X(p.alerta.x)},${M.t - 5}l7,12h-14Z`} />
              <text x={X(p.alerta.x) - 12} y={M.t + 6} textAnchor="end">{p.alerta.texto}</text>
            </g>
          )}
          {p.lineas.map((l) => { const v = ult(l); return v != null && v <= p.dom[1] && v >= p.dom[0]
            ? <circle key={l.nombre} cx={X(ciclo)} cy={Y(v)} r={p.mini ? 3 : 4.5} className={`punto ${l.clase}`} /> : null; })}
          {c != null && (
            <g className="cursor">
              <line x1={px} x2={px} y1={M.t} y2={p.alto - M.b} />
              {p.lineas.map((l) => { const v = l.y[c - 1]; return v != null && v <= p.dom[1] && v >= p.dom[0] ? <circle key={l.nombre} cx={px} cy={Y(v)} r={3.5} className={`punto ${l.clase}`} /> : null; })}
            </g>
          )}
        </svg>
      )}
      {c != null && (
        <div className="globo" style={px > w / 2 ? {right: w - px + 12} : {left: px + 12}}>
          <strong>{tx.grafica.ciclo(c)}</strong>
          {p.lineas.map((l) => <span key={l.nombre}><i className={l.clase} />{p.mini ? '' : l.nombre} <b>{p.formato(l.y[c - 1])}</b></span>)}
          {banda && <span><i className="banda" />{banda.nombre} <b>{tx.grafica.rango(p.formato(banda.lo[c - 1]), p.formato(banda.hi[c - 1]))}</b></span>}
        </div>
      )}
    </div>
  );
});
