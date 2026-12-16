import {META, SITIO, type Idioma} from '../i18n/meta';
import {conIdioma} from './ruta';

const pon = (sel: string, atributo: string, valor: string) => document.head.querySelector(sel)?.setAttribute(atributo, valor);

/** Mantiene idioma, título, descripción y enlaces entre idiomas al navegar sin recargar. `ruta` va sin prefijo. */
export function pintaCabeza(idioma: Idioma, ruta: string, titulo: string | null) {
  const m = META[idioma], url = (i: Idioma) => SITIO + conIdioma(ruta, i);
  document.documentElement.lang = idioma;
  document.title = titulo ? `${titulo} · Vigía` : m.titulo;
  pon('meta[name="description"]', 'content', m.descripcion);
  pon('meta[property="og:locale"]', 'content', m.locale);
  pon('meta[property="og:title"]', 'content', document.title);
  pon('meta[property="og:description"]', 'content', m.ogDescripcion);
  pon('meta[property="og:url"]', 'content', url(idioma));
  pon('meta[property="og:image:alt"]', 'content', m.ogAlt);
  pon('link[hreflang="es"]', 'href', url('es'));
  pon('link[hreflang="en"]', 'href', url('en'));
  pon('link[hreflang="x-default"]', 'href', url('es'));
}
