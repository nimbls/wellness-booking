import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// В разработке запросы к API идут через прокси Vite на `serve` с портом по умолчанию:
// бэкенду не нужен CORS. Интерфейс живёт под /app/, как на сервере (ADR-0054).
// `call.html` — отдельная лёгкая страница видеозвонка для клиента, без интерфейса
// оператора (ADR-0065).
export default defineConfig({
  base: '/app/',
  plugins: [react()],
  build: {
    rolldownOptions: {
      input: { main: 'index.html', call: 'call.html' },
    },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
});
