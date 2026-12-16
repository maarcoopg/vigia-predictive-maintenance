// Lo que el tipado no puede comprobar de la versión en inglés: los datos y las dos páginas HTML.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {META, SITIO} from '../src/i18n/meta.ts';
import {SENSORES_EN} from '../src/i18n/sensores.ts';

const lee = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');

test('todos los sensores de fleet.json tienen descripción en inglés', () => {
  const claves = Object.keys(JSON.parse(lee('public/data/fleet.json')).sensors);
  assert.deepEqual(claves.filter((k) => !SENSORES_EN[k]), []);
});

for (const [idioma, archivo, ruta] of [['es', 'index.html', '/'], ['en', 'en.html', '/en']]) {
  test(`${archivo} declara los metadatos de su idioma`, () => {
    const h = lee(archivo), m = META[idioma];
    for (const s of [
      `<html lang="${idioma}">`, `<title>${m.titulo}</title>`, `name="description" content="${m.descripcion}"`,
      `og:locale" content="${m.locale}"`, `og:title" content="${m.titulo}"`, `og:description" content="${m.ogDescripcion}"`,
      `og:image:alt" content="${m.ogAlt}"`, `og:url" content="${SITIO}${ruta}"`,
      `hreflang="es" href="${SITIO}/"`, `hreflang="en" href="${SITIO}/en"`, `hreflang="x-default" href="${SITIO}/"`,
    ]) assert.ok(h.includes(s), `falta: ${s}`);
  });
}
