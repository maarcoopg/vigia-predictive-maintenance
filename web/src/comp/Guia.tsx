import {useState} from 'react';
import {AnimatePresence, motion} from 'motion/react';
import {X} from 'lucide-react';
import {Enlace} from '../lib/ruta';
import {useIdioma} from '../i18n';

const CLAVE = 'vigia-guia-cerrada';
const leida = () => { try { return localStorage.getItem(CLAVE) === '1'; } catch { return false; } };

/** «Cómo leer esta pantalla»: tres pasos para quien llega sin contexto. Al cerrarla no vuelve a salir. */
export function Guia({visible, onCierra}: {visible: boolean; onCierra: () => void}) {
  const tx = useIdioma().tx.guia;
  const cierra = () => {
    try { localStorage.setItem(CLAVE, '1'); } catch { /* sin almacenamiento: se cierra solo en esta visita */ }
    onCierra();
  };
  return (
    <AnimatePresence initial={false}>
      {visible && (
        <motion.section className="guia" aria-labelledby="t-guia" exit={{opacity: 0, y: -6}} transition={{duration: 0.2, ease: [0.22, 1, 0.36, 1]}}>
          <header>
            <h2 id="t-guia">{tx.titulo}</h2>
            <button type="button" onClick={cierra} aria-label={tx.cerrar}><X size={17} /></button>
          </header>
          <ol>
            <li>{tx.color}</li>
            <li>{tx.zona}</li>
            <li>{tx.ficha}</li>
          </ol>
          <p><Enlace href="/como-funciona">{tx.como}</Enlace><button type="button" className="entendido" onClick={cierra}>{tx.entendido}</button></p>
        </motion.section>
      )}
    </AnimatePresence>
  );
}
/** Estado inicial de la guía: visible hasta que alguien la cierra. */
export const useGuia = () => useState(() => !leida());
