import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: '192.168.20.123',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://192.168.20.123:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  preview: {
    host: '192.168.20.123',
    port: 4173,
  },
})
