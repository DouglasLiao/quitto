import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    // Unit/integration tests only. Cypress component specs (*.cy.*) and
    // Playwright e2e (e2e/) are run by their own tools.
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
    exclude: ['node_modules', 'dist', 'e2e', 'cypress'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json', 'html'],
      // Report every source file, not only the ones a test imported, so the
      // baseline reflects real coverage instead of 100% of one file.
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'node_modules/',
        'src/test/',
        '**/*.d.ts',
        '**/*.config.*',
        '**/mockData',
        '**/index.ts',
        '**/main.tsx',
        '**/.{idea,git,cache,output,temp}',
      ],
      // Coverage gate. Real baseline measured during audit: 1.72% (suite
      // existed, but only covered calendarUtils). After tests for
      // payrollCalculations/apiError/validators/formatters and page-shell
      // component tests: 10.53% stmts / 12.61% branches / 4.60% funcs / 9.48% lines.
      // Thresholds sit just below measured values to avoid flaky boundary trips,
      // and must INCREASE with each task that adds tests — never decrease.
      thresholds: {
        statements: 10,
        branches: 12,
        functions: 4,
        lines: 9,
      },
    },
  },
  resolve: {
    alias: {
      // Match the app's tsconfig path alias (`src/...`) so tests import the
      // same way the app does.
      src: path.resolve(__dirname, './src'),
    },
  },
})
