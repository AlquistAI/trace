/// <reference types="vitest/config" />
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The FastAPI backend (uvicorn alquist_trace.api:app) runs on :8000; /api is proxied to it in dev.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
  // pnpm test: unit and component tests (src/**/*.test.ts[x]) in jsdom, no backend needed
  test: {
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    restoreMocks: true,
    // At most two test workers, so parallel runs (several agents, CI) don't take every core of the machine.
    maxWorkers: 2,
    minWorkers: 1,
  },
});
