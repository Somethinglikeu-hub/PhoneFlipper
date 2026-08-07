import { defineConfig } from 'vite'

export default defineConfig({
  root: '.',
  build: {
    outDir: '../backend/frontend/dist',
    emptyOutDir: true,
    minify: 'esbuild',
  },
  server: {
    port: 3000,
    proxy: {
      '/api': 'http://127.0.0.1:8765',
      '/health': 'http://127.0.0.1:8765',
    }
  }
})