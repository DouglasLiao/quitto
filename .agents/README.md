# Quitto — AI Agent Rules, Hardness Guardrails & System Documentation

This directory provides standardized operational rules, architectural boundaries ("hardness" invariants), and verification commands for AI coding agents working in the **Quitto (PJ Payroll)** monorepo:

- [`gemini.md`](gemini.md) — Gemini / Antigravity instructions
- [`claude.md`](claude.md) — Claude Code / Anthropic instructions
- [`openai.md`](openai.md) — OpenAI / Codex instructions

---

## 1. System Architecture & Documentation Map

- **System Overview:** [`ARCHITECTURE.md`](../ARCHITECTURE.md)
- **Business Flows & Calculation Rules:** [`FLOW_AND_FEATURES.md`](../FLOW_AND_FEATURES.md)
- **Architecture Decision Records (ADRs 0001–0014):** [`docs/adr/README.md`](../docs/adr/README.md)
- **Refactoring Plan & Execution Tracker:** [`REFACTORING_PLAN.md`](../REFACTORING_PLAN.md), [`TASK_TRACKER.md`](../TASK_TRACKER.md)
- **Frontend Audit:** [`docs/audit/FRONTEND_AUDIT.md`](../docs/audit/FRONTEND_AUDIT.md)

### Monorepo Pillars
- `payroll-backend/` — Django 5.2 + DRF + PostgreSQL + Redis (`core/`, `site_manage/`, `users/`, `app_emails/`, `utils/`, `testing/`)
- `payroll-frontend/` — React 19 + TypeScript + Vite + MUI + TanStack Query + `react-intl` (`src/features/`, `src/shared/`, `src/i18n/`)
- `payroll-design-system/` — Shared MUI theme & design tokens (`@payroll/design-system`)
- `payroll-landing-page/` — Public marketing page
- `payroll-nginx/` — Reverse proxy (`/api/` → backend, `/` → frontend/landing)

---

## 2. Hard Invariants ("Hardness" Rules — Never Violate)

1. **Language & i18n Contract (ADR 0011):**
   - All source code, comments, docstrings, tests, configs, and CI workflows **must be in EN-US**.
   - Portuguese UI strings belong **exclusively** in `payroll-frontend/src/i18n/ptbr.json` (paired with `en.json`), consumed via `useI18n()` / `translateMessage()`. Never hardcode Portuguese strings in `.ts`/`.tsx` or `.py` files.
2. **Backend Layering & Dependency Direction (ADRs 0001, 0002, 0005, 0009):**
   - `api/` (thin DRF generics/APIViews) → `application/` (`commands/` writes, `queries/` reads) → `domain/` (pure functions, no ORM) → `infrastructure/` (ORM models, auth, pagination, permissions).
   - `users` inner layers (`application/`, `domain/`, `infrastructure/`) **must never import `site_manage`** (enforced by AST tests in `users/tests/test_super_admin_stats_contract.py`).
   - **No inline/late imports inside functions** in `payroll-backend` — all imports belong at module top-level (enforced by `core/tests/test_import_hygiene.py`).
   - Role-based permission classes live in `users/infrastructure/permissions.py`; compare roles with `UserRole.*`, never string literals.
   - `models.py` at app root is only a re-export shim of `infrastructure/models.py`.
3. **Unified Error Envelope & Message Keys (ADR 0010):**
   - Never return raw `{"error": ...}`, `{"detail": ...}`, or `Response(serializer.errors, 400)` from views.
   - Raise DRF exceptions (`ValidationError`, `PermissionDenied`, `NotFound`, `ConflictError`) using keys from `core/messages.py` (`ErrorMessages.*` / `SuccessMessages.*`), formatted by `core.exceptions.custom_exception_handler`:
     `{"error": {"code": "...", "message": "error.<key>", "field_errors": {...}}}`.
4. **Database & Query Invariants (ADRs 0008, 0012):**
   - Chronological payroll ordering uses `Payroll.reference_date` (indexed `DateField`), never lexicographic `reference_month`.
   - Selectors are pure reads (never `create()` on `GET`, ADR 0007/T-07).
   - No N+1 queries on list endpoints (`company_list_filtered` uses `select_related` + `Count` annotations).
   - Monetary and percentage `CheckConstraint`s are enforced at the PostgreSQL level (`site_manage/migrations/0009_*`) **and** validated in serializers (400, not 500). `Payroll.net_value` is deliberately unconstrained (migration `0010`, ADR 0013, finding N-7).
   - Never modify existing applied migrations; always generate a new migration for schema changes.
5. **Security & Secrets:**
   - Never commit `.env` files, real `SECRET_KEY`s, or tokens.
   - Never log or return raw exception stacktraces to HTTP clients (`custom_exception_handler` handles 500s).
   - Password reset tokens in Redis events are Fernet-encrypted (`utils/token_crypto.py`, ADR 0007).
6. **Frontend Quality Gates:**
   - No `as any`, no missing accessible labels (`eslint-plugin-jsx-a11y`), Prettier formatted, and Vitest coverage thresholds (`vitest.config.ts`) must pass.

---

## 3. Mandatory Verification Commands

- **Backend Lint:** `cd payroll-backend && .venv/bin/ruff check .` (must pass with 0 errors; CI enforces this).
- **Backend Checks & Tests:**
  - `docker compose -f docker-compose.test.yml build backend-test`
  - `docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py check --fail-level WARNING`
  - `docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py makemigrations --check --dry-run`
  - `make test-backend`
- **Frontend & Landing:**
  - `npx prettier --check "payroll-*/src/**/*.{ts,tsx}"`
  - `cd payroll-frontend && npm run build && npm run lint && npm run test:coverage`
  - `npm run lint --workspace=payroll-landing-page && npm run build --workspace=payroll-landing-page`
