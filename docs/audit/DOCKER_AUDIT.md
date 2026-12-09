# DOCKER_AUDIT — Phase 0 (Container Architecture)

> Audit on **2026-12-09**, branch `main` (`9683d1f`).
> No `Dockerfile`, `docker-compose*.yml`, network or volume was changed.
> The development volume `postgres_data` **was neither created nor removed**.

## 1. Service inventory (`docker-compose.yml`)

| Service | Image / build | Ports (host) | Healthcheck | `depends_on` |
|---|---|---|---|---|
| `api-gateway` | `nginx:alpine` | `80:80` | — | backend, frontend, landing-page (no condition) |
| `backend` | build `./payroll-backend`, target `dev` | `8000:8000` | — | `db` (service_healthy), `redis` (service_started) |
| `frontend` | build `.`, `payroll-frontend/Dockerfile`, target `dev` | `5173:5173` | — | backend |
| `landing-page` | build `.`, `payroll-landing-page/Dockerfile`, target `dev` | `5174:5174` | — | backend |
| `db` | `postgres:15-alpine` | `127.0.0.1:5432:5432` | ✅ `pg_isready` | — |
| `redis` | `redis:7-alpine` | `127.0.0.1:6379:6379` | — | — |
| `mailhog` | `mailhog/mailhog:latest` | `1025:1025`, `8025:8025` | — | — |

**Named volumes:** `postgres_data`, `redis_data`.
**Networks:** only the project default (`quitto_default`). Resolution by service
name works; `nginx.conf`, however, points at `container_name`
(`payroll_backend`, `payroll_frontend`, `payroll_landing_page`) instead of the
service names — it works, but it ties the gateway to fixed container names and
prevents scaling replicas.

## 2. Assessment against the policy's requirements (§5)

| # | Requirement | State | Note |
|---|---|---|---|
| 1 | Compose for reproducible environments | ⚠️ | it exists, but it does not come up cleanly (§3) |
| 2 | Persistent named volumes for the database | ✅ | `postgres_data` |
| 3 | Healthchecks on critical dependencies | ⚠️ | only `db`. `redis` and `backend` have none |
| 4 | Dependency conditions | ⚠️ | `db: service_healthy` ✅; `redis: service_started`; `api-gateway` has no condition at all |
| 5 | Configuration through environment variables | ⚠️ | yes, **except `SECRET_KEY`** (§3) |
| 6 | Never hardcode credentials | ⚠️ | the dev password `postgres/postgres` is an inline *default*; acceptable in dev, but it is the same file people use as a reference |
| 7 | Dev and prod separated | ❌ | **there is no production configuration** (§5) |
| 8 | Avoid privileged containers | ✅ | none |
| 9 | Appropriate restart policies | ❌ | **no service declares `restart`** |
| 10 | Communication over the Docker network | ✅ | the default network |
| 11 | Do not expose internal ports needlessly | ✅ | `db` and `redis` bound to `127.0.0.1` — **well done** |
| 12 | Never remove existing volumes in a refactor | ✅ | respected in this audit |

## 3. 🔴 P0 — The development stack does not start

**Verified empirically**, not inferred:

```bash
$ docker compose run --rm --no-deps backend python manage.py check
...
  File "/app/core/settings.py", line 41, in <module>
    raise ValueError("SECRET_KEY environment variable is not set!")
ValueError: SECRET_KEY environment variable is not set!
```

**Cause.** `core/settings.py:39-41` requires `SECRET_KEY` in the environment.
The `backend` service in `docker-compose.yml` enumerates `DEBUG`, `DB_*` and
`REDIS_URL` — **but not `SECRET_KEY`** — and **there is no `env_file`
directive** on any service (`grep -n env_file docker-compose.yml` → nothing).
`load_dotenv()` at `settings.py:21` would look for `/app/.env`, which does not
exist (and must not exist in git).

**Impact.** On a clean clone, `make up` / `docker compose up` takes `backend`
down in a loop. The README and the `Makefile` document a flow that does not
work. Since `restart` is not declared, the container simply dies.

**Fix (two lines, for the infrastructure owner to decide):** declare
`env_file: .env` on the `backend` service **or** add
`- SECRET_KEY=${SECRET_KEY:?SECRET_KEY is required}` to the `environment` list
(the `:?` form fails fast with a clear message instead of an insecure default),
and document `cp .env.example .env` as step zero in the README.

## 4. The backend Dockerfile — analysis

```dockerfile
FROM python:3.11-slim AS base
RUN apt-get update && apt-get install -y build-essential python3-dev ... (WeasyPrint/Cairo/Pango)
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

FROM base AS dev   → CMD runserver 0.0.0.0:8000
FROM base AS test  → CMD pytest
```

**Good practices already met:**
- ✅ An official, slim base image.
- ✅ A **non-root user** (`appuser`) — done correctly.
- ✅ `requirements.txt` copied before the code → the pip layer cache is preserved.
- ✅ `.dockerignore` present and it **excludes `.env` and `.env.*`** → secrets do not enter a layer.
- ✅ Multi-target (`dev`, `test`), which enables the containerized test pipeline.

**Problems:**

| # | Problem | Severity |
|---|---|---|
| D1 | **No production stage.** The `dev` target is the default and runs `manage.py runserver` — a development server, single-threaded, with no static file serving. `gunicorn`/`uvicorn` **are not in `requirements.txt`**. `core/wsgi.py` exists but nothing serves it. There is no way to deploy this image. | 🔴 P0 |
| D2 | **The build is not really multi-stage.** `build-essential`, `python3-dev`, `libffi-dev` (the compilation toolchain) remain in the final image. That increases its size and its attack surface. It should build wheels in a `builder` stage and copy only the runtime. | 🟠 P1 |
| D3 | **Non-deterministic builds.** `Django>=5.0`, `djangorestframework>=3.14`, `pandas>=2.2`, `pytest>=8.0.0` and others carry no exact pin: `docker build` on different dates produces different images. No hashes and no lockfile. | 🟠 P1 |
| D4 | **Incomplete `.dockerignore`.** It does not exclude `db.sqlite3`, `.coverage`, `coverage.xml`, `.ruff_cache/`, `.pytest_cache/`. A local `db.sqlite3` with test data **is copied into the image**. | 🟠 P1 |
| D5 | **No signal handling.** `CMD` is in exec form ✅, but `runserver` does not propagate SIGTERM cleanly; with neither `--init` nor `tini`, shutdown is abrupt. | 🟡 P2 |
| D6 | **A single `requirements.txt`** mixes runtime and test (`pytest`, `pytest-cov`, `factory-boy`, `Faker`, `ruff` all go into the "production" image). The policy and the target structure ask for `requirements/{base,development,production}.txt`. | 🟡 P2 |
| D7 | Dev and test share the **whole** `base` stage, `COPY . .` included. Changing any file invalidates the cache for both. | 🟡 P2 |

## 5. The absence of a production configuration

There is no `docker-compose.prod.yml`, no `docker-compose.override.yml`, and no
`prod` target in the Dockerfile. The concrete consequences:

- The `command:` in compose (`runserver`) **overrides** the image's `CMD`, so
  the execution mode comes from the development orchestration file.
- `STATIC_ROOT` is configured (`settings.py:164`) but **no `collectstatic`**
  happens at build time or in an entrypoint, and nginx does not serve
  `/static/`. With `DEBUG=False`, the Django admin has no CSS.
- The production protections in `settings.py:354-375` (`SECURE_SSL_REDIRECT`,
  HSTS, `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS`) are written and
  correct, but **never exercised**, because there is no production path.

## 6. `docker-compose.test.yml` — assessment

This file is the strongest point of the current infrastructure.

- ✅ A **dedicated, ephemeral** test database (`db-test`) on `tmpfs` — no volume,
  data in RAM, discarded with the container. Isolated from the dev `db`.
- ✅ A `healthcheck` plus `depends_on: condition: service_healthy`.
- ✅ `SECRET_KEY` **is** passed here
  (`test-secret-key-not-for-production-only-ci`), which explains why the suite
  runs and the dev stack does not.
- ✅ Separate targets per suite: `backend-test`, `frontend-unit`,
  `frontend-component`, `frontend-e2e`, `landing-build`.
- ✅ The comment at the top documents the e2e flow (merging the two compose
  files so they share a network) — correct and not obvious.
- ⚠️ `frontend-e2e` depends on a manual `docker compose up -d` + `migrate` +
  `populate_db` beforehand. The `Makefile` wraps it in `make test-e2e`. It
  works, but it is stateful and does not run in CI.
- ⚠️ None of this is wired to CI (see `ENVIRONMENT_AUDIT.md` §11).

## 7. Windows / WSL2 compatibility (§9 of the policy)

| Item | State |
|---|---|
| Line endings | ✅ `.gitattributes` forces LF globally, with binaries marked `binary` |
| Permissions / the execute bit | ⚠️ `recreate_db.sh` has a shebang, but the `+x` bit is not representable on `/mnt/d` |
| Bind mounts | ⚠️ `./payroll-backend:/app` crosses drvfs → slow I/O; the mount overrides the image's `/app`, the `chown` to `appuser` included |
| File watching | ⚠️ requires `CHOKIDAR_USEPOLLING=true` (a symptom of the repo living on `/mnt/d`) |
| Anonymous volume `/app/node_modules` | ✅ the correct pattern, so the host does not overwrite the container's deps |
| Port forwarding | ✅ Windows localhost reaches the published ports |
| Docker DNS | ✅ name resolution works |
| Windows paths in Docker configs | ✅ **none** — every path is a relative POSIX path |

## 8. 🟠 `recreate_db.sh` — a destructive script in the repository

`payroll-backend/recreate_db.sh` does the following without confirmation:

```bash
rm -f db.sqlite3
find . -path "*/migrations/*.py" -not -name "__init__.py" -not -path "./venv/*" -delete
./venv/bin/python manage.py makemigrations users site_manage app_emails
```

- **It deletes every applied migration** — exactly what rule §7 ("never rewrite
  applied migrations casually") forbids.
- It uses `./venv/bin/python` (the legacy local flow), inconsistent with the
  policy of running everything in a container.
- It presumes SQLite; in a Postgres environment it deletes the migrations and
  leaves the database orphaned from its history.
- It has no environment guard: nothing stops someone running it pointed at
  production.

Recommendation: remove it from the repository, or replace it with a management
command behind an explicit guard (`--yes-i-know` plus a block when
`DEBUG=False`). **No action was taken in this audit.**

## 9. Infrastructure priorities

| ID | Action | Severity | Owner |
|---|---|---|---|
| INFRA-1 | Pass `SECRET_KEY` to the `backend` service (`env_file` or `${SECRET_KEY:?}`) and document `cp .env.example .env` | 🔴 P0 | Lead/Infra |
| INFRA-2 | Create a `prod` target in the Dockerfile with `gunicorn` + `collectstatic`; add `gunicorn` to the dependencies | 🔴 P0 | Lead/Infra |
| INFRA-3 | A CI pipeline that runs `check`, `makemigrations --check`, `ruff` and `pytest` on every PR | 🔴 P0 | Infra |
| INFRA-4 | A real multi-stage build (builder/runtime); pin the dependencies; split `requirements/` | 🟠 P1 | Infra |
| INFRA-5 | Complete `.dockerignore` (sqlite, coverage, caches) | 🟠 P1 | Infra |
| INFRA-6 | A healthcheck on `backend`; `restart: unless-stopped`; conditions on `api-gateway` | 🟠 P1 | Infra |
| INFRA-7 | Remove or neutralize `recreate_db.sh` | 🟠 P1 | Infra |
| INFRA-8 | Decide whether to move the repository to `~/projects` on the WSL2 filesystem | 🟡 P2 | **User** |
| INFRA-9 | Make `nginx.conf` point at service names, not `container_name`; serve `/static/` | 🟡 P2 | Infra |
| INFRA-10 | Un-publish committed build artifacts (`.coverage`, `coverage.xml`, `schema.yml`) | 🟡 P2 | Infra |
