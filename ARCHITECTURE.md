# Architecture — Quitto (PJ Payroll)

This document is the architectural overview of the **Quitto** monorepo. For the
feature map and the business flows, see
[`FLOW_AND_FEATURES.md`](FLOW_AND_FEATURES.md) and [`README.md`](README.md). For
the decisions that led to this structure, see the
[ADRs](docs/adr/README.md).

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
└── docs/adr/                 # Architecture Decision Records
```

## Backend (`payroll-backend`)

Django REST Framework organized by app. Apps with meaningful business rules are
layered (Clean Architecture / DDD + CQRS); trivial apps stay flat.

Apps: `users`, `site_manage`, `app_emails`, `core` (project configuration) and
`utils` (shared helpers).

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
├── application/                 # orchestration (CQRS)
│   ├── commands/                # writes: payroll/report/csv/excel/email services
│   └── queries/                 # reads: selectors.py
├── domain/                      # pure logic — ONLY when it exists (ADR 0001)
│   └── payroll_calculator.py
├── infrastructure/              # technical detail (ADR 0005)
│   ├── models.py                # the real ORM models
│   ├── authentication.py        # JWTCookieAuthentication
│   └── pagination.py
├── management/commands/
│   └── populate_db.py           # the single seeder (ADR 0004)
├── migrations/
└── tests/                       # test package (ADR 0003)

users/                           # layered app, WITHOUT domain/ (no domain logic)
├── models.py                    # re-export shim (ADR 0002)
├── api/            (views, serializers, urls)
├── application/    (commands/, queries/)
├── infrastructure/ (models.py, permissions.py — role-based DRF permissions, next to UserRole)
└── tests/

app_emails/                      # trivial app: stays FLAT (ADR 0001)
├── models.py  services.py  views.py  admin.py  tests.py  migrations/

utils/                           # shared helper package (not a layered app)
└── redis_publisher.py

core/                            # Django project configuration
├── settings/                # Split by env: __init__, base, development, production, test
├── exceptions.py            # Unified error envelope (ADR 0010)
├── openapi.py               # schema-only helpers for @extend_schema (ADR 0015)
├── messages.py              # error.* and success.* i18n message keys
├── health.py                # GET /health/ for container healthchecks (ADR 0014)
├── tests/                   # project-wide guards (import hygiene, health)
└── urls.py  asgi.py  wsgi.py
```

### Backend conventions

- **Layers (apps with business rules):** `api/` (HTTP) → `application/`
  (`commands/` writes, `queries/` reads — CQRS) → `domain/` (pure business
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
- **Cross-cutting concerns** (auth, pagination, permissions) live in
  `infrastructure/`; the dotted paths in `core/settings/` point there
  (ADR 0005). Role-based permissions belong to `users`, which owns `UserRole`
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
  command, maps domain exceptions to HTTP errors (e.g.
  `PayrollNotDeletableError` → 409 `ConflictError`) and serializes the result.
  Writes, deletes, transactions and rules live in `application/commands/`.
  Plain CRUD with no rule may still go through the generic `perform_*` and the
  `ModelSerializer` (ADR 0016).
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
  `site_manage/application/commands/_formatting.format_brl` (CSV, Excel,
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

## Architectural decisions (ADRs)

The decisions that shaped this structure live in
[`docs/adr/`](docs/adr/README.md):

- 0001 — Backend layered structure
- 0002 — `models.py` as a re-export shim
- 0003 — Test organization
- 0004 — A single seeder via management command
- 0005 — Cross-cutting concerns in `infrastructure/`
- 0006 — Feature-first frontend
- 0007 — Encrypted reset token for the e-mail worker
- 0008 — Chronological ordering via a derived field
- 0009 — Domain boundary between `users` and `site_manage`, and the direction of
  the dependency
- 0010 — Unified error envelope, message keys and DRF generics
- 0011 — Split settings package and i18n contract
- 0012 — Query optimization, selector aggregation and DB invariants
- 0013 — DB invariants validated at the API; the net value stays unconstrained
- 0014 — Production image (multi-stage, gunicorn) and container health
- 0015 — Class-based views only, reads through selectors, tested OpenAPI schema
- 0016 — Business rules out of the API layer; integration modules are facades

## Known issues / follow-ups

Known problems surfaced during the structural refactor. All of them are already
**resolved** in the security follow-ups; the record is kept for history.

- **Orphaned `site_manage/infrastructure/signals.py`.** ✅ Resolved: the
  `update_draft_payrolls_on_provider_change` receiver was never registered in
  `AppConfig.ready()`. The dead code was removed (ADR 0005, follow-up note);
  recalculation stays explicit, through the endpoint.
- **`tests/test_config_integration.py::test_get_configuration` (`4 != 1`).**
  ✅ Resolved: the endpoint's response is **paginated** (`{count, next,
  previous, results}` = 4 keys), and the test read `len(response.data)` over the
  envelope instead of `results`. The selector
  `payroll_config_list(company_id=...)` always filtered correctly; the fix was
  in the test.
- **Reset token vs. the e-mail worker.** ✅ Resolved: see ADR 0007 — the raw
  token is encrypted (Fernet) and only the ciphertext travels in the Redis
  event; the database still stores only the hash.
- **Receipts for SUPER_ADMIN.** ✅ Decided: deny-by-default (a SUPER_ADMIN with
  no company gets a 404), locked by a regression test.

### Surfaced in the F1–F3 refactor (2026-12-09)

Resolved:

- **The dev stack would not start.** ✅ `docker-compose.yml` did not pass
  `SECRET_KEY`; it now fails with an actionable message when it is missing, and
  `DEBUG` has a development default (with `DEBUG=0` the settings required
  `ALLOWED_HOSTS` and turned on `SECURE_SSL_REDIRECT`, which made the HTTP
  gateway unusable).
- **Payroll listings out of order at a year boundary.** ✅ ADR 0008.
- **A `GET` that wrote to the database.** ✅ ADR 0009.
- **Exception text leaking in 500 responses.** ✅ The `except Exception` blocks
  in the export/report/e-mail views were narrowed to the domain error; any other
  exception propagates to `core.exceptions.custom_exception_handler`, which logs
  it with `exc_info` and returns the standard envelope with no internal detail.
- **Naive dates with `USE_TZ=True`.** ✅ See the conventions above.

**Open, recorded in characterization tests and awaiting a business decision**
(detail in [`TASK_TRACKER.md`](TASK_TRACKER.md), N-1 to N-6): the night-shift
premium pays the whole hour at 1.2× instead of a 20% premium; the business-day
proportionality for mid-month hiring diverges from the docstring and changes the
transport voucher; a provider without a transport voucher still loses
R$ 4.60/month; supplying a hiring date on a payroll whose advance is already
paid returns a 500; and `POST /users/payroll-configs/` is unreachable by
construction.

### Surfaced in the F6 cleanup (2026-12-09)

Resolved:

- **Unvalidated database constraints.** The constraints from migration 0009 had
  turned input mistakes into 500s and made a reachable payroll (net value below
  zero) impossible to create. Serializer validation was added, and the
  `net_value` constraint was withdrawn in 0010 (ADR 0013).
- **No production server.** The `prod` image, `/health/`, the compose
  healthchecks and nginx by service name are covered in ADR 0014.
- **A permission shim that hid a cross-app import.** Covered in the ADR 0009
  follow-up.

**Open:** N-7 (what to do when the discounts exceed the earnings) needs a
business decision. Serving `/static/` in production needs a reverse proxy, which
the repository does not have yet. ~~`check --deploy` still reports 78 OpenAPI
schema warnings~~: resolved by ADR 0015 (0 schema warnings; `check --deploy` is
down to 2 issues, both expected).
