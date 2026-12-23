import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Listen on all interfaces, otherwise the port is not reachable
    // from outside the container.
    host: true,
    port: 5173,
    strictPort: true,
    proxy: {
      // The browser sees one origin, so the backend needs no CORS.
      '/api': {
        target: 'http://backend:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
