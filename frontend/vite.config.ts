import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// В разработке запросы к API идут через прокси Vite на `serve` с портом по умолчанию:
// бэкенду не нужен CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
});
