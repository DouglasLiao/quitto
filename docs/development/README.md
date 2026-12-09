# Development

The step-by-step setup lives in [`README.md` §6–7](../../README.md#6-getting-started-development-environment).
This page collects what the README leaves out.

## Environments and settings

`core/settings/__init__.py` picks the module from `DJANGO_ENV`
(`development` | `production` | `test`). When that is unset, it falls back to
`DEBUG`: truthy means `development`, anything else means `production`
(ADR 0011).

| Context | How it runs | Settings |
|---|---|---|
| Local stack | `docker compose up -d` (`dev` target, `runserver`, code mounted) | `development` (`DEBUG=1` from `.env`) |
| Tests / CI | `make test-backend` (`test` target, ephemeral tmpfs Postgres) | `core.settings.test` (pinned in `pytest.ini`) |
| Production | `docker build --target prod` (gunicorn, see below) | `production` (`DJANGO_ENV` set in the image) |

> With `DEBUG=0` in the local `.env`, the production settings load,
> `SECURE_SSL_REDIRECT` turns on and the plain-HTTP gateway loops. That is why
> `.env.example` ships `DEBUG=1`.

## Gates CI enforces (run them before pushing)

```bash
docker compose -f docker-compose.test.yml build backend-test
docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py check --fail-level WARNING
docker compose -f docker-compose.test.yml run --rm --no-deps backend-test python manage.py makemigrations --check --dry-run
docker compose -f docker-compose.test.yml run --rm --no-deps backend-test ruff check .
make test-backend        # pytest + coverage gate
```

The test image copies the code at build time, so **rebuild it after every
change**. Otherwise you are testing the previous version.

## Health of the local stack

- `docker compose ps`: `backend` should report `(healthy)`. The gateway waits
  for that before it starts.
- `curl http://localhost/api/health/` returns `{"status": "ok"}`. A 503 means
  Django is up but cannot reach the database.

## Production image

```bash
docker build --target prod -t payroll-backend:prod payroll-backend
docker run --rm --env-file prod.env payroll-backend:prod python manage.py migrate   # deploy step
docker run -d --env-file prod.env -p 8000:8000 payroll-backend:prod
```

- Required variables: `SECRET_KEY`, `ALLOWED_HOSTS` and `DB_*`. The
  password-reset flow also needs `REDIS_URL` and `EMAIL_TOKEN_ENCRYPTION_KEY`.
  Optional: `WEB_CONCURRENCY` (gunicorn workers, default 3),
  `CSRF_TRUSTED_ORIGINS` and `SECURE_HSTS_SECONDS`.
- Static files are collected into `/app/staticfiles` at build time. Django does
  **not** serve them with `DEBUG=False`, so the reverse proxy in front has to
  (ADR 0014).
- TLS terminates at the proxy, which must send `X-Forwarded-Proto: https`.
  Otherwise every request except `/health/` is redirected to HTTPS.
