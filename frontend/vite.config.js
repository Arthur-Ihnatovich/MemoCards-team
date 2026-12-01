import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // на Windows «localhost» иногда слушает только IPv6 (::1) — явно указываем IPv4.
    // host: true — открыть dev-сервер для других устройств в сети (см. docs/deployment.md)
    host: '127.0.0.1',
  },
  css: {
    preprocessorOptions: {
      scss: { api: 'modern-compiler' },
    },
  },
  build: {
    rollupOptions: {
      output: {
        // библиотеки — в отдельные файлы: они меняются редко и хорошо кешируются
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          math: ['katex', 'markdown-it'],
        },
      },
    },
  },
  // тесты клиента (npm test): Vitest запускает их в jsdom — «браузере» внутри Node.js
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    css: false,
  },
});
