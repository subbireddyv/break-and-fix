import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

/** The public page. It is a set of files without a server, and GitHub Pages serves it below the name of the repository. */
export default defineConfig({
  root: 'recorded',
  base: '/break-and-fix/',
  plugins: [react()],
  build: { outDir: '../dist-recorded', emptyOutDir: true, assetsInlineLimit: 0, modulePreload: { polyfill: false } },
  preview: { port: 4173, strictPort: true },
})
