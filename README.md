# Quitto: payroll for PJ contractors

Quitto computes and tracks monthly payments to *PJ* contractors (Brazilian
company-to-company service contracts) for several client companies.

## What it does

- **Actors.** A *Super Admin* manages the client companies, their
  subscriptions and the platform defaults. A *Company Admin* manages the
  providers, calculation rules and payrolls of their own company only (every
  query and command is scoped to the tenant).
- **Providers.** A provider has a contract: the monthly value, the advance
  percentage, the transport voucher (`vt_enabled`, `vt_fare`,
  `vt_trips_per_day`) and payment details.
- **Calculation rules.** Each company has a payroll configuration (overtime,
  holiday and night-shift multipliers, the default advance), seeded from a
  template. The calculation itself is pure code in
  `payroll-backend/site_manage/domain/payroll_calculator.py`: prorating by
  business days, overtime, holidays, night shift, DSR, absences, lateness,
  transport voucher, the advance and manual discounts. No taxes are computed.
- **Payroll lifecycle.** One payroll per provider and month (`MM/YYYY`). It is
  editable and deletable only while `DRAFT`. Transitions:
  `DRAFT → CLOSED → PAID`, and `CLOSED → DRAFT` to reopen
  (`site_manage/domain/payroll_status.py`).
- **Reports.** The monthly report, CSV and Excel exports, and the report sent
  by e-mail; a dashboard with monthly totals and trends.

Known gaps and open business decisions are listed in
[`docs/BACKLOG.md`](docs/BACKLOG.md).

## Repository

| Folder | What |
|---|---|
| `payroll-backend/` | Django 5.2 + DRF API, PostgreSQL 15, Redis 7 |
| `payroll-frontend/` | React 19 + TypeScript + Vite + MUI + TanStack Query, i18n via `react-intl` |
| `payroll-design-system/` | Shared MUI theme and tokens (`@payroll/design-system`) |
| `payroll-landing-page/` | Public landing page |
| `payroll-nginx/` | Gateway: `/api/` → backend, `/` → frontend and landing page |

## Documentation

| Question | Where |
|---|---|
| How is the code structured, and which rules apply? | [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| Why was each decision taken? | [`docs/adr/`](docs/adr/README.md) |
| What does the API return, including errors? | [`docs/api/`](docs/api/README.md) (live schema at `/api/docs/`) |
| Environments, CI gates, production image | [`docs/development/`](docs/development/README.md) |
| Database invariants, ordering, migration rules | [`docs/database/`](docs/database/README.md) |
| Theme and page shell of the frontend | [`docs/design-system.md`](docs/design-system.md) |
| What is open | [`docs/BACKLOG.md`](docs/BACKLOG.md) |
| Rules for AI coding agents | [`.agents/`](.agents/README.md) |

## Getting started

Everything runs in containers. The backend refuses to start without
`SECRET_KEY`, so step 0 is required.

```bash
cp .env.example .env          # step 0: adjust the values, never commit .env
docker compose up -d          # gateway, backend, frontends, db, redis, mailhog
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py populate_db   # sample data
```

Then: the application at <http://localhost>, the API at
<http://localhost/api/>, MailHog at <http://localhost:8025>.

The project's Python environment exists only in the container: run `python`,
`pytest` and `ruff` through `docker compose exec backend …`.

## Tests

The suites run in containers (`docker-compose.test.yml`, shortcuts in the
`Makefile`). The backend uses an ephemeral Postgres on `tmpfs` and
factory-boy data with a fixed seed.

```bash
make test                     # backend + frontend (unit + component) + landing
make test-backend             # pytest + coverage gate
make test-frontend-unit       # Vitest + production build
make test-frontend-component  # Cypress (headless Chrome)
make test-landing             # lint + build of the landing page
make test-e2e                 # Playwright against the full stack via the gateway
```

The e2e suite goes through the gateway so the browser and the API share one
origin (the auth cookies are `SameSite=Lax`). It seeds the test user with
`populate_db`. The Cypress and Playwright images are about 1 GB each on the
first pull.
