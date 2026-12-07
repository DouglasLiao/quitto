# syntax=docker/dockerfile:1

# ── Base: system deps + Python requirements ──────────────────────────────────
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

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# ── Dev/prod runtime (default target) ────────────────────────────────────────
FROM base AS dev

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ── Test: runs the pytest suite against the test database ────────────────────
FROM base AS test

# pytest / pytest-django / pytest-cov / factory-boy / Faker come from requirements.txt.
CMD ["pytest"]
