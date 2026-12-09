# 0011 — Split Settings Package and Frontend i18n Contract

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

1. `payroll-backend/core/settings.py` had grown to 418 lines with `if DEBUG` branches mixing local development, test, and production security settings.
2. `payroll-frontend` had hardcoded Portuguese UI strings scattered across components alongside English codebase identifiers.

## Decision

1. **Settings Package (`payroll-backend/core/settings/`):** Split `core/settings.py` into `base.py`, `development.py`, `production.py`, `test.py`, and `__init__.py` without renaming `core/`. `core/settings/__init__.py` selects the environment via `DJANGO_ENV` (falling back to `DEBUG`), preserving `DJANGO_SETTINGS_MODULE=core.settings` in `manage.py`, `wsgi.py`, and `asgi.py`, while `pytest.ini` targets `core.settings.test`.
2. **Repository Language & i18n Contract:** All source code, comments, docstrings, tests, configs, and CI workflows use **EN-US**. Portuguese UI strings live exclusively in `payroll-frontend/src/i18n/ptbr.json` (paired with `en.json`) and are consumed via `react-intl` (`useI18n()` / `translateMessage()`).

## Consequences

- **Positive:** Environment-specific security settings (`SECURE_SSL_REDIRECT`, HSTS, validators) cannot accidentally leak into test or dev runs; UI localization is centralized and testable.
- **Negative:** Developers must add new UI strings to both `ptbr.json` and `en.json` instead of writing inline JSX literals.

## Alternatives considered

- **Rename `core/` to `config/`:** Rejected as cosmetic churn across every entrypoint and container configuration.
