# OpenAI / Codex Agent Instructions — Quitto

See [`README.md`](README.md) for the complete system overview, hardness invariants, and verification commands.

## Execution Rules for OpenAI / Codex

1. **Architecture & Coding Standards:**
   - **Backend (`payroll-backend`):** Python 3.12, Django 5.2, DRF, Ruff (`select = ["E4", "E7", "E9", "F"]`, line length 88). All imports at top-level; selectors for reads, commands for writes, `domain/` for pure math.
   - **Frontend (`payroll-frontend`):** React 19, TypeScript strict (`no-explicit-any`), MUI v7 + `@payroll/design-system`, TanStack Query (`queryKeys.ts`), `react-intl` (`ptbr.json` / `en.json`), Prettier + ESLint (`jsx-a11y`).
2. **Hardness Guardrails:**
   - Never break the unified API error envelope (`{"error": {"code", "message", "field_errors"}}`) or emit hardcoded error strings outside `core/messages.py`.
   - Never hardcode Portuguese strings in `.ts`/`.tsx`/`.py` source files (`ptbr.json` is the sole Portuguese UI file).
   - Never introduce N+1 queries in list serializers or put ORM queries directly in views.
   - Never edit applied migrations or bypass `PayrollService` / `SubscriptionService` invariants.
3. **Required Verification:**
   - Backend: `cd payroll-backend && .venv/bin/ruff check .` and `make test-backend` (must pass 100% with 0 Ruff errors).
   - Frontend: `npx prettier --check "payroll-*/src/**/*.{ts,tsx}"` and `cd payroll-frontend && npm run build && npm run lint && npm run test:coverage`.
