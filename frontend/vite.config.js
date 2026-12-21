import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: Object.fromEntries(
      ['/api', '/upload', '/uploads', '/generate_text_qr'].map(path => [path, {
        target: 'http://127.0.0.1:5001',
        changeOrigin: false,
      }]),
    ),
  },
})
