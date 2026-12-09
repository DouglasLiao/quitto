# 0014 — Production image (multi-stage, gunicorn) and container health

- **Status:** Accepted
- **Date:** 2026-12-09
- **Tasks:** T-22 (INFRA-2, INFRA-4, INFRA-5, INFRA-6, INFRA-9, INFRA-10) of
  [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md)

## Context

- The only way to run the backend was `manage.py runserver`. `gunicorn` was
  declared in `requirements/production.txt`, but no build installed it.
- The image that would have gone to production carried compilers and `-dev`
  headers (`build-essential`, `python3-dev`, …), because there was a single
  build stage.
- `docker compose` had no healthchecks except on `db`. `api-gateway` started as
  soon as the backend container existed, not when it could serve requests.
- `nginx.conf` addressed containers by `container_name`, and `/static/` fell
  through to the Vite dev server, so the Django admin rendered without CSS.
- A `.coverage` file was committed at the repository root.

## Decision

1. **A `prod` target in `payroll-backend/Dockerfile`, built in two stages.**
   `prod-builder` compiles wheels for `requirements/production.txt`. `prod`
   starts again from `python:3.11-slim`, adds only the runtime libraries
   WeasyPrint needs, installs the wheels, runs `collectstatic` at build time and
   serves with `gunicorn core.wsgi:application` (`WEB_CONCURRENCY` workers).
   It runs as a non-root user and the code stays root-owned. `DJANGO_ENV=production`
   is set in the image. Migrations are an explicit deploy step, never part of
   the container start. The `dev` and `test` targets are unchanged.
2. **`GET /health/`** (`core/health.py`) is a plain Django view, independent of
   DRF auth, throttling and the error envelope. It answers 200 when the database
   accepts a query and 503 otherwise, and it never leaks the error. It is exempt
   from `SECURE_SSL_REDIRECT`, so an in-container probe over plain HTTP works in
   production settings. It is **not** part of the public API contract.
3. **Compose:** `backend` has a healthcheck on `/health/` (through `urllib`,
   since the slim image has no `curl`). `api-gateway` waits for
   `service_healthy`. Long-running services use `restart: unless-stopped`.
4. **nginx** addresses compose service names (`backend`, `frontend`,
   `landing-page`) and proxies `/static/` to the backend.
5. **Hygiene:** `.dockerignore` excludes `.env*` (except `.env.example`), and
   test/coverage artifacts are ignored and untracked.

## Consequences

- **Positive:** a deployable image exists, measured at 714 MB against 1.7 GB for
  the dev image, with no compiler, pytest, ruff, factory-boy or Faker. Smoke
  test: `check --deploy` passes, gunicorn boots, `/health/` returns 200 against
  Postgres, and an HTTPS request through the proxy reaches DRF. The dev stack
  starts in dependency order.
- **Negative / open:**
  - With `DEBUG=False`, Django does not serve `/static/`. The files are
    collected in `/app/staticfiles` inside the image, and the production reverse
    proxy has to serve them (a shared volume or a copy step). There is no
    production compose or nginx in the repository yet. Adding WhiteNoise would
    be a new dependency and needs its own decision.
  - `check --deploy` still reports 78 `drf_spectacular` schema warnings
    (W001/W002) from views without a declared serializer. This is follow-up API
    work, not a security issue.

## Alternatives considered

- **Running migrations in the container entrypoint:** rejected. Several
  replicas would race, and a failed migration would put the service into a
  crash loop instead of failing the deploy.
- **A healthcheck on `/admin/login/` or `/schema/`:** rejected. The first
  redirects to HTTPS under production settings and does not prove the database
  is reachable. The second is expensive and noisy.
