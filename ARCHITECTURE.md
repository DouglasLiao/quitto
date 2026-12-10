# Architecture — Quitto (PJ Payroll)

How the **Quitto** monorepo is structured and which rules the code follows.
What the product does is in [`README.md`](README.md); why each rule exists is
in the [ADRs](docs/adr/README.md); what is still open is in
[`docs/BACKLOG.md`](docs/BACKLOG.md).

## Monorepo overview

The repository is a monorepo that isolates responsibilities per pillar:

```
quitto/
├── payroll-backend/          # Django REST Framework API (Python)
├── payroll-frontend/         # React + Vite + TypeScript application
├── payroll-landing-page/     # Landing page
├── payroll-design-system/    # Shared design system (@payroll/design-system)
├── payroll-nginx/            # Reverse proxy (nginx.conf)
├── .agents/                  # AI agent instructions (Gemini, Claude, OpenAI)
├── docker-compose.yml        # Service orchestration
├── Makefile
└── docs/                     # ADRs, API, development, database, backlog
```

## Backend (`payroll-backend`)

Django REST Framework organized by app. Apps with meaningful business rules are
layered (Clean Architecture, with commands and queries kept apart; see
"What this architecture is not" below); trivial apps stay flat.

Apps: `users`, `site_manage`, `app_emails`, `core` (project configuration),
`utils` (shared helpers) and `payroll_lifecycle`, an opt-in CQRS + Event
Sourcing study of the payroll transitions behind
`PAYROLL_LIFECYCLE_EVENT_SOURCED` (ADR 0018).

### Per-app layer diagram (apps with business rules)

```
site_manage/                     # layered app (the complete example)
├── models.py                    # shim: re-exports infrastructure/models.py (ADR 0002)
├── apps.py                      # AppConfig.ready() imports infrastructure.models
├── admin.py
├── api/                         # HTTP delivery
│   ├── views.py
│   ├── serializers.py
│   └── urls.py
├── application/                 # orchestration
│   ├── commands/                # writes: payroll, provider, payroll-config services
│   ├── queries/                 # reads: selectors.py (never write)
│   └── reports/                 # exports: CSV, Excel, monthly report, report e-mail
├── domain/                      # pure logic, no ORM (ADR 0001)
│   ├── payroll_calculator.py    # the calculation engine
│   ├── payroll_status.py        # the payroll state machine
│   ├── dashboard.py  periods.py
│   └── exceptions.py            # DomainError hierarchy (ADR 0017)
├── infrastructure/              # technical detail (ADR 0005)
│   ├── models.py                # the real ORM models
│   └── authentication.py        # JWTCookieAuthentication
├── integration.py               # facade used by users/api (ADR 0016)
├── management/commands/
│   └── populate_db.py           # the single seeder (ADR 0004)
├── migrations/
└── tests/                       # test package (ADR 0003)

users/                           # layered app
├── models.py                    # re-export shim (ADR 0002)
├── api/            (views, serializers, urls, auth_cookies)
├── application/    (commands/, queries/, exceptions.py)
├── domain/         (subscription.py)
├── infrastructure/ (models.py, permissions.py: role-based DRF permissions, next to UserRole)
├── integration.py
└── tests/

app_emails/                      # trivial app: stays FLAT (ADR 0001)
├── models.py  services.py  views.py  admin.py  tests.py  migrations/

utils/                           # shared helper package (not a layered app)
├── redis_publisher.py           # fire-and-forget Redis pub/sub (ADR 0007)
└── token_crypto.py              # Fernet for the reset token

core/                            # Django project configuration
├── settings/                # Split by env: __init__, base, development, production, test
├── errors.py                # DomainError base + ErrorKind (ADR 0017)
├── exceptions.py            # Unified error envelope (ADR 0010)
├── pagination.py            # DEFAULT_PAGINATION_CLASS
├── openapi.py               # schema-only helpers for @extend_schema (ADR 0015)
├── messages.py              # error.* and success.* i18n message keys
├── health.py                # GET /health/ for container healthchecks (ADR 0014)
├── tests/                   # project-wide guards (import hygiene, health)
└── urls.py  asgi.py  wsgi.py
```

### Backend conventions

- **Layers (apps with business rules):** `api/` (HTTP) → `application/`
  (`commands/` writes, `queries/` reads) → `domain/` (pure business
  logic, only when it exists) → `infrastructure/` (ORM + cross-cutting
  concerns).
- **`domain/` is conditional:** it exists only where there is real domain logic,
  as pure functions with no ORM (`site_manage/domain/payroll_calculator.py`,
  `site_manage/domain/periods.py`, `users/domain/subscription.py`).
- **`models.py` is a re-export shim** over `infrastructure/models.py`, with
  explicit imports plus `__all__`, preserving Django's `app_label` (ADR 0002).
- **Trivial apps stay flat** by explicit decision (`app_emails`) — layering an
  almost empty app would be over-engineering (ADR 0001).
- **`utils/`** is a shared helper package, not a layered app.
- **Cross-cutting concerns** (auth, permissions) live in `infrastructure/`,
  pagination in `core/pagination.py`; the dotted paths in `core/settings/`
  point there (ADR 0005). Role-based permissions belong to `users`, which owns `UserRole`
  (ADR 0009, follow-up).
- **Role checks:** `permission_classes` is the guard. An inline
  `request.user.role` check is only for what the class cannot express: a
  `GET` that `IsCustomerAdminOrReadOnly` lets every role through
  (monthly report, dashboard). Compare against `UserRole.*`, never string
  literals.
- **No imports inside functions** anywhere in first-party code (the only
  exception is `AppConfig.ready()`). `core/tests/test_import_hygiene.py`
  enforces it.
- **Tests** live only in each app's `tests/` package; no shadowing `tests.py`
  (ADR 0003).
- **Seeding** only via `manage.py populate_db` (ADR 0004).
- **Whoever owns the model owns the write.** The payroll configuration views and
  service live in `site_manage`, not in `users`, even though they serve URLs
  under `/users/` — `users/api/urls.py` includes
  `site_manage/api/config_urls.py` (ADR 0009).
- **The dependency between the domain apps runs one way only:**
  `site_manage` → `users`. The domain and application layers of `users` **do not
  import `site_manage`**; whatever they need from the other app is **injected**
  by the API layer, always through the public `integration` interface and with a
  top-level import. For example, `CompanyManager.register_company` receives
  `provision_payroll_config`. The suite enforces this with AST-based locks over
  every `users` module outside `api/` and `tests/` (ADR 0009, ADR 0016).
- **`integration.py` modules are facades:** they delegate to selectors and
  commands, and they own no ORM code (ADR 0016).
- **Views do not query.** Every read, including lookups by id, goes through
  `application/queries/selectors.py`. Generic views implement `get_queryset()`
  with a selector. There is no `Model.objects` and no
  `get_object_or_404(Model, ...)` in `api/` (ADR 0015). Query-string filters
  are selector parameters (`provider_list_filtered`, `payroll_list_filtered`),
  never `.filter()` in `get_queryset()` (ADR 0016).
- **Views hold no business rules.** A view parses input, calls a selector or a
  command and serializes the result; domain exceptions reach the central
  exception handler untouched.
  Writes, deletes, transactions and rules live in `application/commands/`.
  Plain CRUD with no rule may still go through the generic `perform_*` and the
  `ModelSerializer` (ADR 0016).
- **Business-rule violations are `DomainError`s** (`core/errors.py`), one
  hierarchy per domain (`site_manage/domain/exceptions.py`,
  `users/application/exceptions.py`). Each declares its kind and message key;
  `core.exceptions.custom_exception_handler` maps it to HTTP. Views do not
  `try/except` to translate errors, and never catch `ValueError`/`Exception`
  (AST guard). The exception text is for logs only (ADR 0017).
- **Commands enforce the tenant.** `PayrollService(company=...)` is mandatory;
  every lookup is scoped to the company and writes lock the row they check
  (`select_for_update` in the same transaction). The payroll lifecycle is the
  state machine in `site_manage/domain/payroll_status.py` (ADR 0017).
- **`application/` has three parts:** `commands/` (writes), `queries/`
  (selectors) and `reports/` (exports: CSV, Excel, monthly report, report
  e-mail). Pagination is cross-cutting and lives in `core/pagination.py`.
- **Logs carry ids, never personal data** (e-mail, username, CNPJ, names),
  with `%`-style lazy formatting (ADR 0017).
- **No `Any`.** Untyped dicts get a `TypedDict` (ADR 0017).
- **Serializers never query.** Counters come from selector annotations;
  derived values come from `domain/` functions (ADR 0016).
- **API views are class-based** (generics for CRUD, `APIView` for actions).
  Serializers live in `api/serializers.py`, and throttling uses `throttle_scope`
  with the global `ScopedRateThrottle` (ADR 0015).
- **The OpenAPI schema is a contract:** every action `APIView` declares
  `@extend_schema`, and `core/tests/test_openapi_schema.py` fails on any
  drf-spectacular warning (ADR 0015).
- **Selectors do not write.** Guaranteeing that configuration data exists is the
  job of a data migration and of the seeder, never of a `GET` (ADR 0009).
- **Payroll ordering is chronological, via a derived field.**
  `Payroll.reference_date` (internal, indexed) does the ordering;
  `reference_month` (`"MM/YYYY"`) remains the public field and the uniqueness
  key (ADR 0008).
- **Always use Django's timezone for dates** (`timezone.localdate()` /
  `localtime()` / `now()`), never `datetime.now()`: the project runs with
  `USE_TZ=True` and `TIME_ZONE="America/Sao_Paulo"` in UTC containers. A test
  scans production code to guard against the regression.
- **Monetary/percentage ranges are enforced twice:** PostgreSQL `CHECK`
  constraints (the last line of defence, including `QuerySet.update()`) and
  serializer validation (400 with an `error.*` key instead of a 500).
  `Payroll.net_value` is deliberately unconstrained (ADR 0013, N-7).
- **Export currency formatting** goes through
  `site_manage/application/reports/_formatting.format_brl` (CSV, Excel,
  monthly report).
- **Images:** the `dev`/`test` Dockerfile targets are for local work and CI.
  `prod` is a multi-stage gunicorn image with static files collected at build
  time. Migrations are a deploy step (ADR 0014).
- **Requirements split per environment:**
  `requirements/{base,development,production}.txt`, with pinned versions. Test
  and lint tooling does not enter the production image; the `requirements.txt`
  at the backend root is only a compatibility shim.

## Frontend (`payroll-frontend/src`)

A **feature-first** layout: each feature co-locates its `api/`, `components/`,
`hooks/` and `pages/`; anything generic lives in `shared/`.

### Feature-first diagram

```
src/
├── App.tsx  main.tsx  App.css  index.css      # entry points at the root
├── features/
│   ├── auth/         api/  context/  pages/
│   ├── dashboard/    api/  components/  hooks/  pages/
│   ├── payroll/      api/  components/  pages/  calculations/
│   ├── providers/    api/  pages/
│   ├── admin/        api/  pages/
│   ├── reports/      pages/
│   └── settings/     pages/
└── shared/
    ├── api/          client.ts            # the base axios instance
    ├── components/   buttons/ dialogs/ table/ routing/ ... (generic UI)
    ├── contexts/     ThemeContext.tsx
    ├── hooks/        useToast.ts
    ├── layouts/      MainLayout.tsx
    ├── pages/        LandingPage.tsx  UnauthorizedPage.tsx
    ├── types/        index.ts
    └── utils/        formatters, validators, calendarUtils, ...
```

### Frontend conventions

- **Feature-first:** a feature's code stays together in
  `src/features/<feature>/`; what is genuinely shared goes to `src/shared/`.
- **Imports through the TypeScript path alias** `src/...`.
- **Base API instance:** `src/shared/api/client.ts`; each feature has its own
  `api/` with the specific clients (e.g.
  `features/dashboard/api/dashboardApi.ts`).
- **The `use*` prefix is for real React hooks only.** A pure calculation
  formerly named `usePayrollCalculations` was renamed to `calculatePayroll` in
  `features/payroll/calculations/payrollCalculations.ts` (ADR 0006).

## What this architecture is not

The folder names say `commands/` and `queries/`, and an event goes to Redis.
That is **not** CQRS or Event Sourcing in the full sense, and nothing here
should be read as if it were:

- **Commands and queries are split in code only.** Both use the same Django
  models and the same PostgreSQL database. There are no read models,
  projections or separate read store; commands return entities.
- **State is stored, not events.** Rows are updated in place; `updated_at` is
  the only trace of a change. There is no event store, replay or audit history
  of payroll transitions.
- **Redis is a fire-and-forget pub/sub, not an event bus.** One event exists
  (`user.password_reset_requested`), published right after the token row is
  saved, with no outbox, retry or persistence; a failed publish is only
  logged. No consumer lives in this repository
  (`docs/BACKLOG.md`, C4).
- **There is no non-relational store.** PostgreSQL is the only database;
  Redis holds nothing durable.

For the current scale this is the right trade-off: a single relational
database keeps every write transactional and every read consistent. If the
need appears, the next steps are, in order: an append-only history table for
payroll transitions (audit), a transactional outbox for the events, and only
then dedicated read models.

The one exception is a study: `payroll_lifecycle` event-sources the payroll
transitions (PostgreSQL event store, optimistic concurrency, a synchronous
status projection, a transactional outbox drained by the `run_projector`
worker into an eventually consistent timeline, replay with
`manage.py rebuild_projections`). It is off by
default and removable; the statements above describe the system with the flag
off ([ADR 0018](docs/adr/0018-event-sourced-payroll-lifecycle-study.md)).

## Decisions and open items

- Why each rule exists: [`docs/adr/`](docs/adr/README.md) (0001–0018).
- What is still open, including the business-rule divergences locked by
  tests: [`docs/BACKLOG.md`](docs/BACKLOG.md).
