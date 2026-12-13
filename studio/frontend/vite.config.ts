import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  base: '/static/studio/',
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      '/studio-api': 'http://127.0.0.1:8000',
      '/studio-assets': 'http://127.0.0.1:8000',
      '/studio-exports': 'http://127.0.0.1:8000',
    },
  },
  build: {
    outDir: '../static/studio',
    emptyOutDir: false,
    rollupOptions: {
      output: {
        entryFileNames: 'assets/app.js',
        chunkFileNames: 'assets/[name].js',
        assetFileNames: 'assets/app[extname]',
      },
    },
  },
})
