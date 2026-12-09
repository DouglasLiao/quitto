# syntax=docker/dockerfile:1

# ── Base: system deps + dependências de RUNTIME ──────────────────────────────
#
# Tarefa T-05: a base instala apenas `requirements/base.txt`. pytest, ruff,
# factory-boy e Faker ficam nos targets `dev`/`test`, e não mais na camada que
# uma imagem de produção herdaria.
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

# Copiado antes do código: mudança no código não invalida a camada de deps.
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/base.txt

COPY . .

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# ── Dev runtime (default target) ─────────────────────────────────────────────
FROM base AS dev

USER root
RUN pip install --no-cache-dir -r requirements/development.txt
USER appuser

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ── Test: runs the pytest suite against the test database ────────────────────
FROM base AS test

USER root
RUN pip install --no-cache-dir -r requirements/development.txt
USER appuser

CMD ["pytest"]
