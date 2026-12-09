# Rules for AI coding agents

Shared by every agent; the per-tool files ([`claude.md`](claude.md),
[`gemini.md`](gemini.md), [`openai.md`](openai.md)) only add tool-specific
notes. The full conventions are in [`ARCHITECTURE.md`](../ARCHITECTURE.md),
the reasons in the [ADRs](../docs/adr/README.md), open items in
[`docs/BACKLOG.md`](../docs/BACKLOG.md). Most rules below are enforced by
tests: breaking one turns CI red.

## Hard rules

1. **Language (ADR 0011).** Code, comments, tests, docs and CI are EN-US.
   Portuguese UI text lives only in `payroll-frontend/src/i18n/ptbr.json`,
   paired with `en.json`, read through `useI18n()`.
2. **Backend layers (ADRs 0001, 0009, 0015, 0016).**
   `api/` → `application/` (`commands/` writes, `queries/` selectors,
   `reports/` exports) → `domain/` (pure, no ORM) → `infrastructure/`.
   - Views never touch models, `.objects`, `transaction` or `django.db`, and
     never `except` `ValueError`/`Exception`/`DomainError`
     (`core/tests/test_views_do_not_touch_models.py`).
   - `users` imports `site_manage` only from `users/api/`, and only
     `site_manage.integration` (`core/tests/test_layer_boundaries.py`).
   - No imports inside functions (`core/tests/test_import_hygiene.py`).
   - Selectors never write; serializers never query.
3. **Errors (ADRs 0010, 0017).** A broken business rule raises a
   `core.errors.DomainError` subclass with a `core/messages.py` key; the
   central handler turns it into
   `{"error": {"code", "message": "error.<key>", "field_errors"}}`. Never
   return raw `{"error": ...}` or `serializer.errors`; never leak exception
   text.
4. **Tenancy (ADR 0017).** `PayrollService(company=...)` is mandatory; every
   lookup is scoped to the company and a write locks the row it checks.
5. **Typing.** No `Any` in Python (use a `TypedDict` or a concrete type), no
   `as any` in TypeScript.
6. **Data.** Order payrolls by `reference_date`, never `reference_month`
   (ADR 0008). Keep the `CHECK` constraints and their serializer validation in
   step (ADR 0013). Never edit an applied migration.
7. **Privacy and secrets.** Logs carry ids, never e-mails, usernames, CNPJs or
   names. Never commit `.env` or real keys.
8. **Dates.** `django.utils.timezone`, never naive `datetime.now()`.

## Verification before reporting

```bash
# backend
cd payroll-backend && .venv/bin/ruff check .
docker compose -f docker-compose.test.yml build backend-test   # rebuild after every change
docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py check --fail-level WARNING
docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py makemigrations --check --dry-run
make test-backend

# frontend and landing page
npx prettier --check "payroll-*/src/**/*.{ts,tsx}"
cd payroll-frontend && npm run build && npm run lint && npm run test:coverage
npm run lint --workspace=payroll-landing-page && npm run build --workspace=payroll-landing-page
```

Report only paths, symbols and results you observed.
