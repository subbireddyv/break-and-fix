import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // Files inside the page would need an exception in the security headers of the server.
  build: { assetsInlineLimit: 0, modulePreload: { polyfill: false } },
})
