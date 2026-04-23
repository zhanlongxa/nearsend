import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  base: './',
  server: {
    proxy: {
      '/api': 'http://localhost:5001',
      '/upload': 'http://localhost:5001',
      '/generate_text_qr': 'http://localhost:5001',
      '/uploads': 'http://localhost:5001',
    }
  }
})
