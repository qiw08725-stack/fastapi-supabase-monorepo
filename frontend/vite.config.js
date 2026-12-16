import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    // Local dev proxy: only used when VITE_API_BASE_URL is empty,
    // so frontend code can call relative paths (/health, /api/items)
    // without CORS. When VITE_API_BASE_URL points at the backend
    // directly (the .env.example default), requests bypass this proxy
    // and rely on the backend ALLOWED_ORIGINS allow-list instead.
    // The proxy does not exist in production builds; on Vercel /
    // Cloudflare Pages always set VITE_API_BASE_URL to the deployed
    // backend HTTPS domain.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
  },
})
