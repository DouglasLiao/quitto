# Gemini / Antigravity Agent Instructions — Quitto

Read [`README.md`](README.md) for the full system map, hardness guardrails, and verification commands before making changes.

## Execution Rules for Gemini / Antigravity

1. **Follow Existing Architecture:** Respect Clean Architecture / CQRS boundaries (`api/` → `application/` → `domain/` → `infrastructure/`) and ADRs 0001–0012 in [`docs/adr/README.md`](../docs/adr/README.md).
2. **Hardness Checks (Non-Negotiable):**
   - **No inline imports** inside Python functions (`payroll-backend`).
   - **No `site_manage` imports** inside `users/application/`, `users/domain/`, or `users/infrastructure/` (locked by AST tests).
   - **No hardcoded natural-language error/success strings** in backend views/serializers — always use `core.messages.ErrorMessages` / `SuccessMessages` (`"error.*"` / `"success.*"`) and raise DRF exceptions so `custom_exception_handler` formats them.
   - **No hardcoded Portuguese UI strings** in `payroll-frontend/src/` — add keys to both `src/i18n/ptbr.json` and `src/i18n/en.json` and consume via `useI18n()`.
   - **No `as any`** in TypeScript; preserve `jsx-a11y` accessible labels (`aria-label`, `role`).
3. **Editing & Verification Discipline:**
   - Read targeted line ranges rather than whole large files.
   - Never alter applied Django migrations, lockfiles (unless adding an explicitly requested dependency), or `.env` secrets.
   - After backend edits, verify `.venv/bin/ruff check .` (0 errors) and `make test-backend` (Docker ephemeral Postgres).
   - After frontend edits, run Prettier, `npm run build`, `npm run lint`, and `npm run test:unit` / `test:coverage`.
