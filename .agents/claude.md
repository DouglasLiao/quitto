# Claude Code Agent Instructions — Quitto

Read [`README.md`](README.md) for the complete system documentation, hardness guardrails, and verification commands.

## Execution Rules for Claude

1. **Domain & Layer Boundaries:**
   - Keep views thin (`ListAPIView`, `ListCreateAPIView`, `RetrieveUpdateDestroyAPIView` for CRUDs; explicit `APIView` for domain actions).
   - Put all DB reads/aggregations in `application/queries/selectors.py` and all writes/transactions in `application/commands/`.
   - Keep `domain/payroll_calculator.py` pure (zero ORM/Django imports).
   - Never introduce cross-app cycles (`users` must not import `site_manage` in inner layers) or inline imports inside functions.
2. **Contract & Hardness Invariants:**
   - Backend errors must raise DRF exceptions with `core.messages.ErrorMessages` keys; never return raw `{"error": ...}` or `serializer.errors`.
   - Frontend UI text must go into `payroll-frontend/src/i18n/ptbr.json` and `en.json` via `useI18n()`. All code, comments, and tests remain EN-US.
   - Respect PostgreSQL `CheckConstraint`s on monetary (`>= 0`) and percentage (`0..100` / `>= 0`) fields.
   - Keep `pytest.ini` pointing to `core.settings.test` and `core/settings/` split (`base`, `development`, `production`, `test`).
3. **Pre-Report Verification:**
   - Always run `cd payroll-backend && .venv/bin/ruff check .` and `make test-backend` after backend changes.
   - Always run `npm run build && npm run lint && npm run test:coverage` in `payroll-frontend` after frontend changes.
   - Report only directly observed file paths, symbols, and command results.
