import {useState} from 'react';
import {AnimatePresence, motion} from 'motion/react';
import {X} from 'lucide-react';
import {Enlace} from '../lib/ruta';

const CLAVE = 'vigia-guia-cerrada';
const leida = () => { try { return localStorage.getItem(CLAVE) === '1'; } catch { return false; } };

/** «Cómo leer esta pantalla»: tres pasos para quien llega sin contexto. Al cerrarla no vuelve a salir. */
export function Guia({visible, onCierra}: {visible: boolean; onCierra: () => void}) {
  const cierra = () => {
    try { localStorage.setItem(CLAVE, '1'); } catch { /* sin almacenamiento: se cierra solo en esta visita */ }
    onCierra();
  };
  return (
    <AnimatePresence initial={false}>
      {visible && (
        <motion.section className="guia" aria-labelledby="t-guia" exit={{opacity: 0, y: -6}} transition={{duration: 0.2, ease: [0.22, 1, 0.36, 1]}}>
          <header>
            <h2 id="t-guia">Cómo leer esta pantalla</h2>
            <button type="button" onClick={cierra} aria-label="Cerrar la guía"><X size={17} /></button>
          </header>
          <ol>
            <li><b>El color avisa.</b> Gris es normal; ámbar, sensores que se apartan de lo habitual; rojo, muy apartados.</li>
            <li><b>Pulsa una zona del motor</b> o su rótulo de abajo para ver sus sensores. «Separar módulos» abre el motor.</li>
            <li><b>Abre la ficha de una máquina</b> y activa «Mostrar la vida real» para comprobar si el modelo acertó.</li>
          </ol>
          <p><Enlace href="/como-funciona">Cómo funciona por dentro</Enlace><button type="button" className="entendido" onClick={cierra}>Entendido</button></p>
        </motion.section>
      )}
    </AnimatePresence>
  );
}
/** Estado inicial de la guía: visible hasta que alguien la cierra. */
export const useGuia = () => useState(() => !leida());
