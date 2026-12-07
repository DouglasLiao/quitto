# syntax=docker/dockerfile:1

# ── Base: workspace install + sources ────────────────────────────────────────
FROM node:20-alpine AS base

WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node payroll-landing-page/package.json ./payroll-landing-page/
COPY --chown=node:node payroll-design-system/package.json ./payroll-design-system/

RUN npm install

COPY --chown=node:node payroll-landing-page/ ./payroll-landing-page/
COPY --chown=node:node payroll-design-system/ ./payroll-design-system/

# ── Dev runtime (default target) ─────────────────────────────────────────────
FROM base AS dev

EXPOSE 5174
CMD ["npm", "run", "dev", "--workspace=payroll-landing-page", "--", "--host", "0.0.0.0", "--port", "5174"]

# ── Test: lint + production build (no test runner yet) ───────────────────────
FROM base AS test

CMD ["sh", "-c", "npm run lint --workspace=payroll-landing-page && npm run build --workspace=payroll-landing-page"]
