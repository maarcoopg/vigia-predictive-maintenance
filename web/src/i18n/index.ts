import {idiomaDe, useRuta} from '../lib/ruta';
import {FORMATO, type Formato} from '../lib/formato';
import {es, type Textos} from './es';
import {en} from './en';
import type {Idioma} from './meta';

export const TEXTOS: Record<Idioma, Textos> = {es, en};

/** Idioma de la página, que sale solo de la URL, con sus textos y su formato de números. */
export function useIdioma(): {idioma: Idioma; tx: Textos; f: Formato} {
  const idioma = idiomaDe(useRuta());
  return {idioma, tx: TEXTOS[idioma], f: FORMATO[idioma]};
}
