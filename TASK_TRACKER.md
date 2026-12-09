# TASK_TRACKER

Execution state of [`REFACTORING_PLAN.md`](REFACTORING_PLAN.md). Extracted from
§4 of the plan at the moment of authorization, as promised there.

**Authorization received:** F1–F5 (T-01 … T-17), then **F6** (T-18 … T-22)
on 2026-12-09. In F6, the items that depend on pending user decisions
(no. 4–7 in §7 of the plan) were **not** applied. They are listed below as
`BLOCKED`.

Possible statuses: `PENDING` · `ANALYZING` · `IN_PROGRESS` · `BLOCKED` ·
`REVIEW` · `VALIDATED` · `COMPLETED`.

## Baseline × current state

| Metric | Before (audit) | Now | How it was measured |
|---|---|---|---|
| Backend tests | 29 | **504** | `make test-backend` |
| Total coverage | 46% | **91%** | same |
| OpenAPI schema warnings / errors | 75 / 112 | **0 / 0** | `manage.py spectacular --validate --fail-on-warn` |
| `check --deploy` issues | 88 | **2** (W004 HSTS opt-in, W009 CI key) | `check --deploy` with production settings |
| ORM accesses in `api/` | 14 | **0** | `grep` for `.objects.` / `get_object_or_404(Model` |
| Business rules / `.filter` / writes / transactions in views | 8 rules, 4 `.filter` sites, 1 `transaction.atomic` | **0** | `core/tests/test_views_do_not_touch_models.py` |
| `users` inner layers importing `site_manage` | 1 (`company_manager.py`) | **0** | `core/tests/test_layer_boundaries.py` (AST) |
| `payroll_calculator` (calculation core) | **0%** | **100%** | `--cov=site_manage.domain` |
| `payroll_service` | 13% | **99%** | `--cov=...payroll_service` |
| `ruff` findings | 22 | **0** | `ruff check .` |
| `E402` / `F811` / `F821` | 4 / 6 / 0 | **0 / 0 / 0** | same |
| Dev stack starts (`docker compose up`) | **no** | **yes** | boot + `migrate` + a real request |
| Backend CI | non-existent | `backend-ci.yml` | each step validated in a container |
| `users/api/views.py` | 920 lines | 675 lines (serializers, throttles and business rules moved out; schema declarations added) | `wc -l` |
| Imports inside functions (first-party) | 34 | **1** (`AppConfig.ready`, allowed) | `core/tests/test_import_hygiene.py` |
| Deployable production image | none | `prod` target, 714 MB, gunicorn | `docker build --target prod` + smoke test |

## F1 — Unblock and protect

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-01 | `SECRET_KEY` in compose | Infra | **COMPLETED** | compose aborts with a clear message without the variable; with it, `up -d` + `migrate` + `GET /payrolls/` → 401 with the standard envelope |
| T-02 | Calculator tests | Test | **COMPLETED** | 103 tests; domain coverage **0% → 100%** |
| T-03 | `PayrollService` tests | Test | **COMPLETED** | 58 tests; coverage **13% → 99%** |
| T-04 | Backend CI | Infra | **COMPLETED** | every step run in a container; the 60% coverage gate passes at 79% |
| T-05 | `requirements/` + pins | Infra | **COMPLETED** | the `base` target proven without pytest/ruff/factory-boy/Faker; Django stays at 5.2.20; suite green after the rebuild |

## F2 — Measured bugs

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-06 | `reference_month` ordering | DB+Django | **COMPLETED** | 31 tests; migration reverted and re-applied against a real Postgres with 4 rows preserved; 700 seeded payrolls come out in chronological order |
| T-07 | No more writes on reads | Django+DB | **COMPLETED** | 14 tests; 10 consecutive `GET`s create no row at all; exactly 1 default template in a seeded database |
| T-08 | No exception leak in a 500 | Django+Sec | **COMPLETED** | 10 tests; a forced `ExcelService` failure returns a clean envelope and records `exc_info` in the log |
| T-09 | Timezone-aware dates | Django | **COMPLETED** | 11 tests with `timezone.now` frozen at 01:30 UTC on 01/01/2026 (22:30 on 31/12 in São Paulo) |

## F3 — Domain boundaries

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-10 | Config/templates to their owner | Domain+Django | **COMPLETED** | 42 contract tests written **before** the move, re-run **unchanged** afterwards — all green |
| T-11 | End of the import cycle | Domain | **COMPLETED** | 19 tests; AST-based locks prove zero `site_manage` imports in the inner layers of `users` and zero late imports |

## F4 — API and views — **COMPLETED**

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-12 | A single error envelope | API+Django | **COMPLETED** | Unified `is_valid(raise_exception=True)` and `NotFound(ErrorMessages.NOT_FOUND)` across `ProviderListCreateAPIView`, `PayrollDetailAPIView`, and `ReceiptDownloadAPIView`; 317/317 tests green |
| T-13 | DRF generics | API+Django | **COMPLETED** | Converted 12 hand-written CRUD `APIView`s in `site_manage/api/views.py` and `users/api/views.py` to DRF generics (`ListAPIView`, `ListCreateAPIView`, `RetrieveUpdateDestroyAPIView`) |
| T-14 | Settings package | Infra+Django | **COMPLETED** | Split `core/settings.py` into `core/settings/{__init__,base,development,production,test}.py` and updated `pytest.ini` (`core.settings.test`); `check --fail-level WARNING` green |
| T-15 | API description | API | **COMPLETED** | Updated `SPECTACULAR_SETTINGS["DESCRIPTION"]` with JWT transport, roles (`SUPER_ADMIN`, `CUSTOMER_ADMIN`, `PROVIDER`), and `ScopedRateThrottle` limits |

## F5 — Performance — **COMPLETED**

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-16 | N+1 on `/users/companies/` (32 queries for 10 rows) | Perf+DB | **COMPLETED** | Added `select_related("subscription")` + `Count` annotations in `company_list_filtered()`; verified constant **2 queries** for both 10 and 50 companies in `test_company_list_performance.py` |
| T-17 | Dashboard/stats | Perf+Django | **COMPLETED** | Consolidated `payroll_stats_for_user()` (1 query), `dashboard_stats_for_company()` (2 queries), and moved monthly aggregation/trends/recent activity into `dashboard_overview_for_company()`; verified **4 queries** on `/dashboard/` in `test_dashboard_and_stats.py` |

## F6 — Cleanup and documentation — **COMPLETED except the items blocked by decisions**

> Note on the starting point: commit `9d795c7` had already applied part of F6
> (the shared `format_brl`, the `CHECK` constraints in migration 0009, the
> removal of the role decorators and of two empty `save()` overrides,
> `.dockerignore`, and the blocking lint gate in CI), but without the required
> validation, and **the suite was red** (1 failed / 322: the T-20 test called
> `.getvalue()` on `bytes`). Validating that work turned up the regression
> recorded under T-21.

| ID | Task | Agent | Status | Validation performed |
|---|---|---|---|---|
| T-18 | Zero lint findings + no local imports | Django | **COMPLETED** | `ruff check .` → 0, and the CI gate is blocking (no `continue-on-error`). The last late imports (`conftest.py` fixtures) were hoisted. **New** `core/tests/test_import_hygiene.py` scans all 92 first-party modules and fails on any import inside a function (only `AppConfig.ready()` is allowed) |
| T-19 | Dead code | Reviewer+Django | **COMPLETED (partial: decision no. 4 pending)** | 10 characterization tests (`test_role_guards_contract.py`) written **first** and green against the old code, then re-run unchanged. Removed: 5 inline role checks that `IsCustomerAdminOrReadOnly` made unreachable, plus their 5 dead `ErrorMessages` keys; the unreachable `SUPER_ADMIN` branch in provider-create; the `users/api/permissions.py` shim; `SubscriptionService.can_add_provider` (no callers). Role literals → `UserRole.*` in permissions, selectors, views and serializers. The permission classes moved to `users/infrastructure/permissions.py`: the shim had been hiding a `users → site_manage` import that the ADR 0009 guard caught once the shim was gone (ADR 0009, follow-up). **Kept until decision no. 4:** `Payment` + `/receipt/<pk>/`, `absence_hours` and `vt_discount` |
| T-20 | A single `_format_currency` | Django+Test | **COMPLETED** | The third implementation (`ReportService`, no thousands separator) now uses `format_brl(group_thousands=False)`. 41 tests compare `format_brl` against **verbatim copies** of the 3 legacy implementations across 12 amounts (0 to 99,999,999.99), plus end-to-end checks on the CSV, the XLSX (read back with openpyxl) and the monthly report. Fixed the red test from `9d795c7` |
| T-21 | Database constraints | DB | **COMPLETED (N-7 open)** | Data audit on the dev database: 700 payrolls, **0** violations. **Regression found and fixed:** with 0009, (a) an out-of-range value sent to the API became an `IntegrityError` → 500, and (b) a payroll whose discounts exceed its earnings (reachable, see N-7) could not be created at all → 500. Fix: range validation in `ProviderSerializer` / `PayrollMathTemplateSerializer` / `PayrollConfigurationSerializer` (400, new key `error.validation_percentage_out_of_range`, translated in `en.json`/`ptbr.json`), and migration **0010** withdraws only `payroll_net_value_non_negative`. 0010 was applied, reverted and re-applied on the real dev Postgres, with 700 rows preserved. 25 tests in `test_database_invariants.py` (constraints under `.update()`, 400s, boundaries, negative net). ADR 0013 |
| T-22 | Infra + docs | Infra+Lead | **COMPLETED (partial: decisions no. 5, 6, 7 pending)** | **INFRA-2/4:** `prod` multi-stage target (wheels built in `prod-builder`; runtime with no compiler, pytest, ruff or Faker; `collectstatic`; gunicorn 27.0.1; non-root user). Smoke test against the dev Postgres: `check --deploy` → only W004 (HSTS, opt-in by design) besides schema warnings; `/health/` → 200; HTTPS through the proxy reaches DRF (401 envelope). **INFRA-5:** `.dockerignore` also excludes `.env*`. **INFRA-6:** `GET /health/` (DB ping, 503 without leaking detail, exempt from the SSL redirect, 4 tests), compose healthcheck on `backend`, gateway waits for `service_healthy`, `restart: unless-stopped`. **INFRA-7:** `recreate_db.sh` no longer exists. **INFRA-9:** nginx uses service names and proxies `/static/` (the admin CSS returns 200 through the gateway). **INFRA-10:** `.coverage` untracked and ignored. `.env.example`: `EMAIL_HOST/PORT` added, and `DEBUG=1` (with `DEBUG=0` the stack looped on the SSL redirect). Docs: `ARCHITECTURE.md`, ADRs 0013/0014, follow-up notes in 0009 and 0012, `docs/{architecture,development,api,database}/`. **Not applied (decisions):** a removal date for `close/`, `mark-as-paid/` and `reopen/` (no. 5); paginating `companies/<pk>/admins` and `/providers` (no. 6); CSRF in the cookie flow (no. 7) |

Validation for the whole of F6, run in a container after the last change:
`check --fail-level WARNING` clean, `makemigrations --check` clean,
`ruff check .` clean, **403 passed / 0 failed**, coverage 85%. Frontend:
115 tests plus the build, green (the i18n change).

## F7 — Post-F6 review: backend API layer — **COMPLETED**

Plan: §8.1 of `REFACTORING_PLAN.md`. Decision records: ADR 0015 and ADR 0016.

| ID | Task | Status | Validation performed |
|---|---|---|---|
| B-01 | Reads through selectors (no ORM in `api/`) | **COMPLETED** | 14 → 0 sites. 15 characterization tests (`test_api_reads_through_selectors.py`) green against the old code and after: the 403/404 distinction in `calculate`, the 404 bodies of company/subscription actions, template/config detail, receipt scoping (existing `test_receipt_auth.py`) |
| B-02 | Split `users/api/views.py`; function views → `APIView` | **COMPLETED** | 3 serializers moved to `users/api/serializers.py`. The 7 `@api_view` functions are `APIView`s with `throttle_scope`. `FunctionScopedRateThrottle` + 3 subclasses deleted. 19 characterization tests (`test_auth_views_contract.py`): bodies, cookies, 401/405, each throttle limit (3/h; 5/h shared by request and confirm; 10/h), green before and after |
| B-03 | Usable OpenAPI schema | **COMPLETED** | 75 warnings / 112 errors → 0 / 0. `check --deploy` 80 → 2. JWT cookie+Bearer auth extension, `@extend_schema` on 28 views, typed method fields, `swagger_fake_view` guards. Locked by `core/tests/test_openapi_schema.py`. Dev stack: `/api/schema/` and `/api/docs/` → 200 |

| B-05 | `ConflictError` in `core/exceptions.py` | **COMPLETED** | Moved with B-08; 409 envelope (`code: conflict`) locked by the DRAFT-only delete test |
| B-08 | Business rules, writes and queries out of views/serializers; ADR 0009 by injection | **COMPLETED** | 40 characterization tests (`test_business_rules_out_of_views.py` in `site_manage` and `users`) green before and after. New commands: `ProviderService`, `PayrollService.delete_payroll`, `PayrollConfigService.{ensure_default_config,update_template,delete_template}`, `CompanyManager.{delete_company,register/approve/reject_and_notify}`, `UserService.send_password_reset`. New `domain/periods.py` and `users/domain/subscription.py`. New selectors `provider_list_filtered`, `payroll_list_filtered`, `provider_list_for_company`, `provider_count_total`, `user_get_by_login`. `CompanyManager` receives `provision_payroll_config`. Guards: extended view scan and `core/tests/test_layer_boundaries.py`. Dev stack: schema 200, protected routes 401, reset request 200 |

Suite after F7: **504 passed**, coverage 91%. `check`, `makemigrations --check`
and `ruff` are clean.

Open from the same review (see §8 of the plan): B-04 (`payroll_service`
configuration branches), B-07 (Portuguese
`status_display` literals, decision no. 12), and the **frontend** items FE-01
to FE-10 (not authorized, decision no. 13).

## New findings, recorded in tests and **not fixed**

Found while writing the F1–F3 tests. Each one is locked by a characterization
test, with the reason stated in the test itself, because fixing them changes
money that is paid out or changes the API contract — a decision for the business
owner, not for the refactor.

| # | Where | What | The test that locks it |
|---|---|---|---|
| N-1 | `payroll_calculator.calculate_night_shift_premium` | The 1.20 multiplier pays the **whole** hour at 1.2×, not a 20% premium. Night hours are already in the monthly workload ⇒ it pays 120% extra | `test_night_shift_formula_hours_x_rate_x_multiplier` |
| N-2 | `payroll_calculator.calculate_worked_days` | The docstring says 12 days for a 20/01 hiring; the code returns 10 (it converts calendar days into business days). This multiplies the transport voucher: R$ 184.00 × R$ 220.80 | `test_worked_days_mid_month_hiring_is_prorated_over_business_days` |
| N-3 | `payroll_service` + `vt_discount` | A provider with `vt_enabled=False` still loses R$ 4.60/month: `create_payroll` writes `vt_discount=provider.vt_fare` and the calculation treats that as a "legacy manual voucher" | `test_create_payroll_without_voucher_still_charges_a_single_fare` |
| N-4 | `_calculate_payroll_values` | Supplying a hiring date on a payroll that already has an advance breaks with a `ValueError` (percentage 103.33% > 100) → **500**. The same applies on creation: a provider with an advance hired mid-month cannot have a payroll at all | `test_recalculate_with_hired_date_breaks_when_the_advance_exceeds_the_base` |
| N-5 | `POST /users/payroll-configs/` | Unreachable: `company` is `read_only` in the serializer ⇒ an INSERT with a null `company_id` ⇒ **500**. The only path that works is `apply-template/` | `test_creating_a_config_with_post_is_broken_today` |
| N-7 | `calculate_net_value` + the `Payroll` model | Nothing stops the discounts (absences, lateness, manual discounts, an advance already paid) from exceeding the earnings, so `net_value` comes out **negative** and is saved that way. Migration 0009 briefly forbade it, which turned the case into a 500. 0010 restores the original behaviour. Allow it (the provider "owes"), clamp to 0, or reject with a 400? | `test_payroll_with_discounts_above_earnings_is_created_with_negative_net` |
| N-6 | `calculate_month_days` (docstring) | The example says `(25, 6)` for 01/2026; the correct answer is `(26, 5)` — the code is right, the docstring went stale | `test_worked_days_full_month_without_absences` |

Two defects **introduced during F3 and caught by `ruff` before any commit**, both
already fixed: `populate_db.py` with an unterminated string (the seed command
would not have run) and `get_object_or_404` without an import after the
mid-file imports were removed from `users/api/views.py` (the subscription views
would have broken at runtime, with no test coverage to warn about it). That is
the practical justification for keeping lint in CI even as a non-blocking step.

## Environment items that remain open

- **C4** — password reset publishes an event to Redis and **no consumer exists**
  in this repository or in the compose file: the e-mail is not delivered.
  Pending decision no. 10.
- ~~**INFRA-8**~~: no longer applies. Observed on 2026-12-09, the repository
  is at `~/Estudos/quitto` on a native Linux filesystem, not on `/mnt/d`.
- ~~**INFRA-2**~~: resolved in T-22 (the `prod` target installs and runs
  gunicorn 27.0.1).
- ~~`SMTP_*` × `EMAIL_*`~~: resolved in T-22 (`EMAIL_HOST/PORT` added to
  `.env.example`; `SMTP_*` kept for the external worker).
- **Static files in production:** the `prod` image collects them, but Django
  does not serve them with `DEBUG=False`, and the repository has no production
  reverse proxy or compose yet. To be decided when the deploy target exists
  (ADR 0014).
- **OpenAPI schema:** `check --deploy` still reports **78** `drf_spectacular`
  warnings (50 W001 + 28 W002). T-13 had predicted about 2. They come from
  function-based views and `APIView`s without `serializer_class`. This is
  follow-up API work, not a security issue.
- **Orphaned i18n keys:** the 5 `error.payroll_*_admin_only` keys removed from
  the backend remain in `en.json`/`ptbr.json`. They are harmless, and can be
  cleaned up in the next frontend pass.
