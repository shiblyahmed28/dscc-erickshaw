import path from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    css: false,
    coverage: {
      provider: 'v8',
      include: ['src/**'],
      exclude: ['src/**/*.test.*', 'src/test/**', 'src/**/*.d.ts'],
      reporter: ['text-summary', 'html', 'lcov'],
      reportsDirectory: './coverage',
      // CI gate (docs/TESTING.md): `make test-fe-ci` fails below this. Never lower without approval.
      // 70% of src/shared is the target for Phase 7; the gate for now is 60% lines and statements.
      thresholds: { 'src/shared/**': { lines: 60, statements: 60 } },
    },
  },
})
