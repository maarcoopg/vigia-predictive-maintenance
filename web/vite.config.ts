import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';

// El motor 3D (three) va en su propio trozo y solo se descarga cuando hace falta.
export default defineConfig({
  base: '/',
  plugins: [react()],
  build: {chunkSizeWarningLimit: 800},
});
