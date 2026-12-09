# syntax=docker/dockerfile:1

# -- Base: system deps + RUNTIME dependencies -----------------------------------
#
# Task T-05: base installs only `requirements/base.txt`. pytest, ruff,
# factory-boy, and Faker live in the `dev`/`test` targets, and no longer in
# the layer that a production image would inherit.
FROM python:3.11-slim AS base

# System dependencies for WeasyPrint/ReportLab (PDF/receipt rendering).
RUN apt-get update && apt-get install -y \
  build-essential \
  python3-dev \
  python3-pip \
  python3-setuptools \
  python3-wheel \
  python3-cffi \
  libcairo2 \
  libpango-1.0-0 \
  libpangocairo-1.0-0 \
  libgdk-pixbuf-2.0-0 \
  libffi-dev \
  shared-mime-info \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copied before the code: code changes do not invalidate the deps layer.
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/base.txt

COPY . .

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# -- Dev runtime (default target) ----------------------------------------------
FROM base AS dev

USER root
RUN pip install --no-cache-dir -r requirements/development.txt
USER appuser

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# -- Test: runs the pytest suite against the test database ---------------------
FROM base AS test

USER root
RUN pip install --no-cache-dir -r requirements/development.txt
USER appuser

CMD ["pytest"]

# ==============================================================================
# PRODUCTION (INFRA-2 / INFRA-4)
# ==============================================================================
# A real multi-stage build: compilers and headers live only in `prod-builder`;
# the `prod` image gets prebuilt wheels plus the runtime shared libraries, and
# none of the dev/test tooling. Build with:
#   docker build --target prod -t payroll-backend:prod payroll-backend
#
# Required at runtime: SECRET_KEY, ALLOWED_HOSTS, DB_* (and REDIS_URL,
# EMAIL_TOKEN_ENCRYPTION_KEY for the password-reset flow). Migrations are a
# deploy step, not part of the container start:
#   docker run --rm --env-file prod.env payroll-backend:prod python manage.py migrate

# -- prod-builder: compile wheels for every production dependency --------------
FROM python:3.11-slim AS prod-builder

RUN apt-get update && apt-get install -y --no-install-recommends \
  build-essential \
  libffi-dev \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY requirements/ requirements/
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements/production.txt

# -- prod: slim runtime served by gunicorn -------------------------------------
FROM python:3.11-slim AS prod

# XDG_CACHE_HOME: appuser has no home, so Fontconfig (WeasyPrint) needs a
# writable cache directory.
ENV PYTHONDONTWRITEBYTECODE=1 \
  PYTHONUNBUFFERED=1 \
  DJANGO_ENV=production \
  WEB_CONCURRENCY=3 \
  XDG_CACHE_HOME=/tmp/.cache

# Runtime-only shared libraries for WeasyPrint (no compilers, no -dev headers).
RUN apt-get update && apt-get install -y --no-install-recommends \
  libcairo2 \
  libpango-1.0-0 \
  libpangocairo-1.0-0 \
  libgdk-pixbuf-2.0-0 \
  shared-mime-info \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements/ requirements/
RUN --mount=type=bind,from=prod-builder,source=/wheels,target=/wheels \
  pip install --no-cache-dir --no-index --find-links=/wheels \
  -r requirements/production.txt

COPY . .

# Static files are baked into the image at build time. The dummy SECRET_KEY
# and ALLOWED_HOSTS only satisfy settings import; they are never used to serve.
RUN SECRET_KEY=collectstatic-build-only ALLOWED_HOSTS=build.invalid \
  python manage.py collectstatic --noinput

# The code stays root-owned and read-only for the process user; the home dir
# exists because gunicorn 27 keeps its control socket there.
RUN useradd --system --create-home appuser
USER appuser

EXPOSE 8000
# gunicorn reads WEB_CONCURRENCY for the worker count.
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "--error-logfile", "-"]
