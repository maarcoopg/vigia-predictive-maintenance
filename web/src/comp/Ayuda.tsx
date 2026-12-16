import {useCallback, useEffect, useId, useLayoutEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {useIdioma} from '../i18n';
import type {Termino} from '../i18n/es';

/**
 * Botón «?» junto a un término. Se abre al pulsar (ratón, dedo o teclado) y se cierra con Escape,
 * pulsando fuera o con el mismo botón. La explicación va en una capa fija para que ningún contenedor la recorte.
 */
export function Ayuda({t, claro = false}: {t: Termino; claro?: boolean}) {
  const [abierta, abre] = useState(false), [pos, ponPos] = useState<{left: number; top: number; arriba: boolean} | null>(null);
  const boton = useRef<HTMLButtonElement>(null), capa = useRef<HTMLDivElement>(null), id = useId();
  const {tx} = useIdioma(), {titulo, texto} = tx.glosario[t];

  const coloca = useCallback(() => {
    const b = boton.current?.getBoundingClientRect();
    if (!b) return;
    const ancho = Math.min(300, innerWidth - 24), alto = capa.current?.offsetHeight ?? 140;
    const left = Math.min(Math.max(12, b.left + b.width / 2 - ancho / 2), innerWidth - ancho - 12);
    const arriba = b.bottom + alto + 12 > innerHeight - 70 && b.top - alto - 12 > 0;
    ponPos({left, top: arriba ? b.top - alto - 8 : b.bottom + 8, arriba});
  }, []);
  useLayoutEffect(() => { if (abierta) coloca(); }, [abierta, coloca, texto]);
  useEffect(() => {
    if (!abierta) return;
    const tecla = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.stopImmediatePropagation(); abre(false); boton.current?.focus(); } };
    const fuera = (e: PointerEvent) => { const n = e.target as Node; if (!capa.current?.contains(n) && !boton.current?.contains(n)) abre(false); };
    addEventListener('keydown', tecla, true); addEventListener('pointerdown', fuera); addEventListener('scroll', coloca, {passive: true}); addEventListener('resize', coloca);
    return () => { removeEventListener('keydown', tecla, true); removeEventListener('pointerdown', fuera); removeEventListener('scroll', coloca); removeEventListener('resize', coloca); };
  }, [abierta, coloca]);

  return (
    <>
      <button type="button" ref={boton} className={`ayuda${claro ? ' claro' : ''}`} aria-expanded={abierta} aria-controls={abierta ? id : undefined}
        aria-label={tx.ayuda(titulo)} onClick={(e) => { e.preventDefault(); e.stopPropagation(); abre(!abierta); }}>
        <span aria-hidden="true">?</span>
      </button>
      {abierta && createPortal(
        <div ref={capa} id={id} role="note" className={`explica${pos?.arriba ? ' arriba' : ''}`} style={pos ? {left: pos.left, top: pos.top} : {visibility: 'hidden'}}>
          <b>{titulo}</b>{texto}
        </div>, document.body)}
    </>
  );
}
