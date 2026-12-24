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
    // Keep the browser's Host header: the backend compares it with Origin.
    proxy: {
      '/api': { target: 'http://127.0.0.1:8765', changeOrigin: false },
      '/health': { target: 'http://127.0.0.1:8765', changeOrigin: false },
    }
  }
})