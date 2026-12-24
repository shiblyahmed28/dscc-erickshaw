import path from 'node:path'
import os from 'node:os'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Vitest 5 defaults to `availableParallelism() - 1` workers, deliberately leaving one core idle.
// The unit suite is short and memory-light, so it takes every core instead (ADR-X47).
const ALL_CORES = Math.max(os.availableParallelism?.() ?? os.cpus().length, 1)

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    css: false,
    // Longer than Testing Library's own wait (5 s, src/test/setup.ts): with the default of 5 s one
    // slow query under load used up the whole test (X11 I-14).
    testTimeout: 20_000,
    // Use every CPU thread: the default is cores - 1. `fileParallelism` keeps the files of one
    // suite together; the workers split the files between them.
    maxWorkers: ALL_CORES,
    fileParallelism: true,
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
