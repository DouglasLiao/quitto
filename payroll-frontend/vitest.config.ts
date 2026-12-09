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
      // Gate de cobertura. Baseline real medido na auditoria: 1,72% (a suíte
      // existia, mas cobria só calendarUtils). Depois dos testes de
      // payrollCalculations/apiError/validators/formatters e dos testes de
      // componente da casca de página: 10,53% stmts / 12,61% branches /
      // 4,60% funcs / 9,48% lines.
      // O valor fica logo abaixo do medido para não travar em variação de
      // borda, e deve SUBIR a cada tarefa que adiciona testes — nunca descer.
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
