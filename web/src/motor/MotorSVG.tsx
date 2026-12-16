import type {CSSProperties, KeyboardEvent} from 'react';
import * as P from './perfil';
import type {Escalon, Modulo, P2, Zona} from './perfil';
import {mezcla} from '../lib/color';
import {useIdioma} from '../i18n';

const pts = (p: P2[], s = 1) => p.map(([x, r]) => `${x.toFixed(3)},${(-r * s).toFixed(3)}`).join(' ');
const camino = (p: P2[], s = 1) => `M${pts(p, s)}Z`;
const doble = (p: P2[]) => camino(p) + camino(p, -1);
const alabes = (e: Escalon[], estator: boolean) => e.filter((q) => !!q.estator === estator)
  .map(({x, rh, rt, c}) => [1, -1].map((s) => `M${x - c * 0.42},${-rh * s}L${x - c * 0.36},${-rt * s}L${x + c * 0.42},${-rt * s}L${x + c * 0.36},${-rh * s}Z`).join('')).join('');
const relleno = (p: P2[]) => `M${pts(p)} L${[...p].reverse().map(([x, r]) => `${x.toFixed(3)},${r.toFixed(3)}`).join(' ')}Z`;

const FAN = [1, -1].map((s) => `M-1.68,${-0.43 * s}C-1.78,${-0.8 * s} -1.72,${-1.2 * s} -1.6,${-1.555 * s}L-1.36,${-1.555 * s}C-1.32,${-1.1 * s} -1.28,${-0.8 * s} -1.3,${-0.47 * s}Z`).join('');
const OGV = [1, -1].map((s) => `M-0.6,${-0.96 * s}L-0.48,${-1.6 * s}L-0.26,${-1.61 * s}L-0.42,${-0.97 * s}Z M0.02,${-1.0 * s}L0.1,${-1.62 * s}L0.46,${-1.62 * s}L0.42,${-1.01 * s}Z`).join('');

// Un trazado por módulo; se calculan una sola vez
const LLENO: Record<Zona, string> = {
  fan: FAN + relleno([...P.OJIVA, [-1.28, 0.47]]),
  bypass: doble(P.CAPO_FAN) + doble(P.CAPO_NUCLEO) + OGV,
  lpc: doble(P.CARCASA_LPC) + alabes(P.ETAPAS_LPC, false),
  hpc: doble(P.CARCASA_HPC) + alabes(P.ETAPAS_HPC, false),
  comb: doble(P.CARCASA_COMB) + doble(P.LLAMA_EXT) + doble(P.LLAMA_INT) + [1, -1].map((s) => `M1.2,${-0.74 * s}L1.26,${-0.74 * s}L1.25,${-0.46 * s}L1.21,${-0.46 * s}Z`).join(''),
  hpt: doble(P.CARCASA_HPT) + alabes(P.ETAPAS_HPT, false),
  lpt: doble(P.CARCASA_LPT) + alabes(P.ETAPAS_LPT, false),
};
const TAMBOR: Partial<Record<Zona, string>> = { // masas que giran y anillo de la llama, en tono más bajo
  lpc: relleno([[-1.2, 0.44], [-1.0, 0.555], [-0.5, 0.562], [-0.08, 0.528]]),
  hpc: relleno([[-0.02, 0.33], [0.06, 0.366], [0.6, 0.381], [1.14, 0.39]]),
  hpt: relleno([[1.68, 0.33], [1.72, 0.39], [2.03, 0.388]]),
  lpt: relleno([[2.08, 0.37], [2.12, 0.402], [2.6, 0.426], [3.02, 0.445]]),
  comb: doble([[1.28, 0.5], [1.34, 0.54], [1.5, 0.54], [1.66, 0.49], [1.66, 0.4], [1.5, 0.375], [1.34, 0.375], [1.28, 0.42]]),
};
const ESTATOR: Partial<Record<Zona, string>> = {
  lpc: alabes(P.ETAPAS_LPC, true), hpc: alabes(P.ETAPAS_HPC, true), hpt: alabes(P.ETAPAS_HPT, true), lpt: alabes(P.ETAPAS_LPT, true),
};
const SILUETA: Record<Zona, string> = { // versión reducida: masas, sin álabes sueltos
  ...LLENO,
  lpc: relleno([[-1.0, 0.82], [-0.7, 0.845], [-0.3, 0.8], [-0.04, 0.7]]), hpc: relleno([[0, 0.68], [0.3, 0.615], [0.8, 0.525], [1.12, 0.49]]),
  comb: relleno([[1.18, 0.55], [1.36, 0.67], [1.56, 0.66], [1.66, 0.6]]), hpt: relleno([[1.72, 0.6], [2.02, 0.62]]),
  lpt: relleno([[2.08, 0.63], [2.4, 0.715], [2.75, 0.8], [3.02, 0.835]]),
};
const ORDEN: Zona[] = ['bypass', 'fan', 'lpc', 'hpc', 'comb', 'hpt', 'lpt'];
const FIJO = {entrada: doble(P.ENTRADA), tobera: doble(P.TOBERA) + relleno(P.CONO)};

type Props = {
  zonas: Partial<Record<Zona, number | null>>; base: string; neutra?: string; detalle?: boolean;
  explotado?: boolean; sel?: Zona | null; onElige?: (z: Zona) => void; titulo?: string; className?: string;
};

/** Sección longitudinal del motor. Sirve de miniatura y de respaldo cuando no hay 3D. */
export default function MotorSVG({zonas, base, neutra, detalle, explotado, sel, onElige, titulo, className}: Props) {
  const {tx} = useIdioma();
  const mueve = (m: Modulo): CSSProperties | undefined => {
    if (!detalle) return undefined;
    const [x] = P.SEPARA[m];
    return {transform: explotado ? (m === 'bypass' ? 'translate(0px, 2.9px)' : `translate(${x}px, 0px)`) : 'none'};
  };
  const caja = !detalle ? '-2.85 -2.05 7.2 4.1' : explotado ? '-4.7 -2.3 11.6 7.6' : '-2.95 -2.15 7.4 4.3';
  const tecla = (z: Zona) => (e: KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onElige?.(z); } };
  return (
    <svg viewBox={caja} className={className} role={titulo ? 'group' : undefined} aria-label={titulo} aria-hidden={titulo ? undefined : true} preserveAspectRatio="xMidYMid meet">
      {detalle && <path d={`M${explotado ? -4.4 : -2.8},0H${explotado ? 6.8 : 4.4}`} className="eje" />}
      {detalle && <path d="M-1.6,-.1H2.9V.1H-1.6Z" fill={neutra ?? base} opacity=".6" />}
      <path d={FIJO.entrada} fill={neutra ?? base} style={mueve('entrada')} className="modulo" />
      <path d={FIJO.tobera} fill={neutra ?? base} style={mueve('tobera')} className="modulo" />
      {ORDEN.map((z) => (
        <g key={z} style={mueve(z)} className={`modulo${onElige ? ' pulsable' : ''}${sel === z ? ' sel' : ''}${sel && sel !== z ? ' apagado' : ''}`}
          {...(onElige ? {role: 'button', tabIndex: 0, 'aria-label': tx.zona[z].largo, 'aria-pressed': sel === z, onClick: () => onElige(z), onKeyDown: tecla(z)} : {})}>
          <path d={detalle ? LLENO[z] : SILUETA[z]} fill={mezcla(base, zonas[z])} />
          {detalle && TAMBOR[z] && <path d={TAMBOR[z]} fill={mezcla(base, zonas[z])} opacity=".42" />}
          {detalle && ESTATOR[z] && <path d={ESTATOR[z]} fill={mezcla(base, zonas[z])} opacity=".5" />}
        </g>
      ))}
    </svg>
  );
}
