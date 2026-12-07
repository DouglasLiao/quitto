# syntax=docker/dockerfile:1

# ── Base: workspace install + sources ────────────────────────────────────────
FROM node:20-alpine AS base

WORKDIR /app
RUN chown node:node /app
USER node

# Workspace manifests first for better layer caching.
COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node payroll-frontend/package.json ./payroll-frontend/
COPY --chown=node:node payroll-design-system/package.json ./payroll-design-system/

RUN npm install

COPY --chown=node:node payroll-frontend/ ./payroll-frontend/
COPY --chown=node:node payroll-design-system/ ./payroll-design-system/

# ── Dev runtime (default target) ─────────────────────────────────────────────
FROM base AS dev

EXPOSE 5173
CMD ["npm", "run", "dev", "--workspace=payroll-frontend", "--", "--host", "0.0.0.0"]

# ── Test: unit (Vitest, jsdom — no browser) + production build ───────────────
FROM base AS test

CMD ["sh", "-c", "npm run test:unit --workspace=payroll-frontend && npm run build --workspace=payroll-frontend"]

# ── Component tests (Cypress, real browser) ──────────────────────────────────
# Cypress is unsupported on Alpine/musl, so this stage uses the official
# cypress/included image (Debian + browsers preinstalled).
FROM cypress/included:15.21.2 AS component

WORKDIR /app
COPY package.json package-lock.json ./
COPY payroll-frontend/package.json ./payroll-frontend/
COPY payroll-design-system/package.json ./payroll-design-system/
RUN npm install
COPY payroll-frontend/ ./payroll-frontend/
COPY payroll-design-system/ ./payroll-design-system/

WORKDIR /app/payroll-frontend
# Entrypoint of cypress/included is `cypress`, so pass only its args here.
CMD ["run", "--component", "--browser", "chrome"]

# ── End-to-end tests (Playwright, real browsers) ─────────────────────────────
# Uses the official Playwright image (Debian + browsers + OS deps).
FROM mcr.microsoft.com/playwright:v1.58.2-noble AS e2e

WORKDIR /app
COPY package.json package-lock.json ./
COPY payroll-frontend/package.json ./payroll-frontend/
COPY payroll-design-system/package.json ./payroll-design-system/
RUN npm install
COPY payroll-frontend/ ./payroll-frontend/
COPY payroll-design-system/ ./payroll-design-system/

WORKDIR /app/payroll-frontend
CMD ["npx", "playwright", "test"]
