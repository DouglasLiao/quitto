# Flow, Logic and Architecture: Payroll System (PJ Payroll)

This document maps every feature, flow and the overall logic of the payroll
system for PJ contractors (*Pessoa Jurídica* — Brazilian company-to-company
service contracts), together with the architectural detail of the application.

---

## 1. Architectural overview (monorepo)

The repository takes a well-organized **monorepo** approach, split into the main
pillars below, which isolates the responsibilities of the backend, the frontends
(application and landing page) and the global styling:

- `payroll-backend`
- `payroll-frontend`
- `payroll-landing-page`
- `payroll-design-system`
- `payroll-nginx`

## 2. Backend (Django REST Framework)

The backend stands out for its organization and its use of modern software
engineering practice, leaving Django's traditional MVC pattern ("fat models, fat
views") behind for a model that scales.

### 2.1 Architectural pattern: Clean Architecture & Domain-Driven Design (DDD)

Inside the main bounded contexts (modules such as `site_manage` and `users`), the
structure follows Clean Architecture, split strictly into these layers:

- **`api/`**: the presentation layer (controllers). This is where `views.py`,
  `urls.py` and `serializers.py` live. Its only job is to expose the endpoints
  and handle the HTTP bridge.
- **`application/`**: the coordination core. This is where the orchestration of
  complex business rules lives. Note the internal split into CQRS (Command Query
  Responsibility Segregation) with the `commands/` and `queries/` folders, plus
  the utility services (e-mails, CSV).
- **`domain/`**: pure business logic, independent of the database and of any
  framework. This is where `payroll_calculator.py` lives.
- **`infrastructure/`**: where `models.py` (the database) actually lives. This
  layer implements the technical detail (persistence and ORM mapping).

## 3. Frontend (React + Vite + TypeScript)

The frontend reflects a carefully considered design too, aimed at quick
maintenance, safe data flow and a consistent UI.

### 3.1 Client state vs. server state

- **Server state**: all API communication and request-state management goes
  through **React Query (`@tanstack/react-query`)**. That delegates the heavy
  caching, loading, retry and revalidation (`invalidateQueries`) logic to the
  library, keeping the components clean.
- **Client/global state**: global client state uses React's own Context API
  (`AuthContext` and `ThemeContext`), which is enough and avoids pulling in a
  heavyweight store library (such as Redux).

### 3.2 UI structure and consistency (central design system)

- The project builds on the UI and theme intelligence extracted into the
  `@payroll/design-system` package.
- By isolating the themes, `payroll-frontend` and `payroll-landing-page` stay in
  step, which limits visual discrepancies — one of the biggest traps in systems
  that have "two faces" (app and landing page). All of it is wrapped in a
  customized **Material UI (MUI)**, giving consistency across the whole
  ecosystem.

### 3.3 Role-based access control in routing

The system's routes (`App.tsx`) delegate to the `ProtectedRoute` component to
handle restrictions at the interface level. Separating the Super Admin, Customer
Admin and Provider areas through the folder hierarchy in `pages/` keeps
maintenance straightforward for each persona.

### 3.4 Typed API integration (services / Axios)

With the **feature-first** layout, the API clients are co-located in each
feature (`src/features/*/api`, e.g. `features/dashboard/api/dashboardApi.ts`,
`features/admin/api/superAdminApi.ts`), on top of the shared base instance in
`src/shared/api/client.ts`. That modularizes the API connections completely and
makes this the single point where the TypeScript contracts apply.

---

## 4. System actors

- **Super Admin:** full access to the platform; manages subsidiary companies and
  audits overall payments and system configuration.
- **Company Admin:** manages the providers, the calculation templates and the
  payrolls of their own company only.
- **Provider:** may be able to view their own payment receipts or history (where
  the frontend enables it).

## 5. Main features and logic

### 5.1. Entity management

- **Companies:** register several companies (CNPJs) under the same account. Each
  company can have custom business-day rules (e.g. commercial calendar vs. a
  fixed 30-day month).
- **Providers:** register contracts, the monthly fee (`monthly_value`), the
  transport voucher configuration (`vt_enabled`, `vt_fare`,
  `vt_trips_per_day`), and the default payment methods.
- **Math templates:** create reusable models holding the default rules and
  variables that can be applied to payrolls, which keeps the system workable for
  large teams.

### 5.2. Payroll calculation logic (payroll engine)

The calculation engine processes:

- **Proportional salary:** based on absences and on the month's configured
  business days (Workalendar vs. the 30-day rule).
- **Automatic discounts:** absences and occasional manual discounts.
- **Automatic/manual additions:** overtime (parameterized by the agreed
  percentage), bonuses, transport voucher.
- **Taxes and fees:** INSS/IRRF computations or invoice-issuing fees, where
  retentions are configured.
- _The logic is unified behind robust backend services (Django), with strong
  test coverage (unit and e2e) and Clean Architecture._

### 5.3. Payroll lifecycle (flow)

1. **Monthly setup:** the admin picks the reference month/year.
2. **Generation / template application:** the system fills the payroll for each
   provider from their contract (base value).
3. **Variable entries:** the admin enters the month's variables for each
   provider (overtime, absences, and so on).
4. **Validation (preview):** the calculations are simulated on the fly and the
   system shows the net amount payable.
5. **Audit:** the calculations are reviewed against the payment policies to
   ensure there are no anomalies.
6. **Approval and payment:** the admin approves the payroll and the status moves
   to "Paid".
7. **Communication:** a notification (e-mail service) goes out with a detailed
   receipt (PDF/HTML) to the provider, confirming the deposit.

### 5.4. Architecture

The infrastructure uses a robust monolithic approach with logical separation by
domain:

- **Backend (Django REST Framework):** separate route groups (users API,
  core/site manage, auth). Heavy use of the `Services`/`UseCases` pattern and
  CQRS.
- **Frontend (React + Vite + TypeScript):** a UI rich in custom components
  (Material UI/Tailwind) with server state managed through React Query.
- **E-mail service:** the module responsible for sending closing PDFs to the
  providers. Configured with MailHog for testing.

## 6. Getting started (development environment)

The whole stack runs in containers. **Step 0 is not optional:** the backend
refuses to start without `SECRET_KEY` (see `core/settings/base.py`), and compose
aborts with an explicit message when the variable is missing.

```bash
cp .env.example .env          # step 0 — required; adjust the values
docker compose up -d          # brings up gateway, backend, frontends, db, redis, mailhog
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py populate_db   # sample data
```

After that: the application at <http://localhost>, the API at
<http://localhost/api/>, MailHog at <http://localhost:8025>.

`.env` is ignored by git (`.gitignore`) and must **never** be committed. Use
`.env.example` as the only versioned reference for the variables that exist.

Useful commands inside the container (never run `python`/`pytest`/`ruff`
directly in the host's PowerShell — the project's Python environment only exists
in the container):

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend ruff check .
```

## 7. Tests and pipeline (Docker)

The entire build and test run happens in containers, reproducibly and isolated
from the local machine. The orchestrator is `docker-compose.test.yml`, with
shortcuts in the `Makefile`.

### Split by tool (frontend)

Each layer uses the tool that fits it best — there is no overlap:

- **Vitest** (unit, jsdom): pure logic and utilities, no browser.
- **Cypress 15** (component, real Chrome): isolated components rendered in a real
  browser. Cypress 15 is required because Vite 7 is ESM-only (earlier versions
  fail with `ERR_REQUIRE_ESM`).
- **Playwright** (e2e, real browsers): end-to-end flows against the full stack.

### Backend

`pytest` + `pytest-django` against a dedicated, **ephemeral** test Postgres
(`db-test`, on `tmpfs` — it lives in RAM and is discarded). The test database is
created at the start of the run and dropped at the end, so every run starts
clean. Test data comes from **factory-boy + Faker** (`pt_BR` locale, fixed seed
for reproducibility).

### Commands

```bash
make test                     # backend + frontend (unit + component) + landing
make test-backend             # pytest on the ephemeral Postgres
make test-frontend-unit       # Vitest + production build
make test-frontend-component  # Cypress (headless Chrome)
make test-landing             # lint + build of the landing page
make test-e2e                 # Playwright against the stack via api-gateway
```

The e2e suite runs against the **full stack through `api-gateway`**, so that the
browser and the API share one origin (cookies/JWT work — `SameSite=Lax`
requires the same origin). The `make test-e2e` target brings the stack up,
applies the migrations, seeds the test user (`populate_db` →
`admin@techsolutions.com`) and then runs the specs.

> The component (`cypress/included`) and e2e (`playwright`) images are large; the
> first pull downloads roughly 1 GB each. The other layers (backend, unit,
> landing) are light and fast.

## 8. Product differentiators (value proposition)

- **No manual errors:** every transport voucher, absence and overtime entry
  applies to the scheduled daily base.
- **Simple multi-tenancy:** a good fit for startups/agencies with several CNPJs
  or subsidiaries.
- **Security and logging:** every change to registration data or to the
  calculations is logged.
- **Speed:** with templates and bulk actions, a payroll closes in minutes.
