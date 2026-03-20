import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        // Use localhost for local development, backend for Docker
        target: process.env.VITE_API_BASE_URL || 'http://localhost:8000',
        changeOrigin: true,
        configure: (proxy, options) => {
          proxy.on('error', (err, req, res) => {
            console.error('🚨 Proxy error:', err);
            console.error('🚨 Proxy error details:', {
              message: err.message,
              code: err.code,
              address: err.address,
              port: err.port,
              url: req.url,
              method: req.method,
              headers: req.headers
            });
          });
          proxy.on('proxyReq', (proxyReq, req, res) => {
            console.log('📤 Proxy request:', req.method, req.url, '->', proxyReq.path);
            console.log('📤 Proxy request headers:', req.headers);
            console.log('📤 Proxy request body:', req.body);
          });
          proxy.on('proxyRes', (proxyRes, req, res) => {
            console.log('📥 Proxy response:', proxyRes.statusCode, req.url);
            console.log('📥 Proxy response headers:', proxyRes.headers);
          });
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    css: true,
    setupFiles: './src/test/setup.ts',
  },
})
