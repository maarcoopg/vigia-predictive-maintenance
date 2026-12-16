import {defineConfig, type Connect, type Plugin} from 'vite';
import react from '@vitejs/plugin-react';

// En local, /en y /en/* sirven en.html, igual que las redirecciones de netlify.toml.
const paginaInglesa: Connect.NextHandleFunction = (req, _res, sigue) => {
  if (/^\/en(\/[^.]*)?(\?.*)?$/.test(req.url ?? '')) req.url = '/en.html';
  sigue();
};
const rutasEnIngles: Plugin = {
  name: 'rutas-en-ingles',
  configureServer(s) { s.middlewares.use(paginaInglesa); },
  configurePreviewServer(s) { s.middlewares.use(paginaInglesa); },
};

// El motor 3D (three) va en su propio trozo y solo se descarga cuando hace falta.
export default defineConfig({
  base: '/',
  plugins: [react(), rutasEnIngles],
  // Una página por idioma, con el mismo código: cambian el idioma declarado, el título y la vista previa al compartir.
  build: {chunkSizeWarningLimit: 800, rolldownOptions: {input: ['index.html', 'en.html']}},
});
