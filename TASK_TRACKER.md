# TASK_TRACKER

Execution state of [`REFACTORING_PLAN.md`](REFACTORING_PLAN.md). Extracted from
§4 of the plan at the moment of authorization, as promised there.

**Authorization received:** apply up to **F5** (T-01 … T-17).
**F6 onwards is not authorized** and was not started.

Possible statuses: `PENDING` · `ANALYZING` · `IN_PROGRESS` · `BLOCKED` ·
`REVIEW` · `VALIDATED` · `COMPLETED`.

## Baseline × current state

| Metric | Before (audit) | Now | How it was measured |
|---|---|---|---|
| Backend tests | 29 | **321** | `make test-backend` |
| Total coverage | 46% | **82%** | same |
| `payroll_calculator` (calculation core) | **0%** | **100%** | `--cov=site_manage.domain` |
| `payroll_service` | 13% | **99%** | `--cov=...payroll_service` |
| `ruff` findings | 22 | **0** | `ruff check .` |
| `E402` / `F811` / `F821` | 4 / 6 / 0 | **0 / 0 / 0** | same |
| Dev stack starts (`docker compose up`) | **no** | **yes** | boot + `migrate` + a real request |
| Backend CI | non-existent | `backend-ci.yml` | each step validated in a container |
| `users/api/views.py` | 920 lines | 735 lines | `wc -l` |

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

## F6 — Cleanup and documentation — **NOT AUTHORIZED**

| ID | Task | Agent | Status | Note |
|---|---|---|---|---|
| T-18 | Zero lint findings | Django | `PENDING` | dropped from 22 to **7** findings as a side effect of T-10/T-11; orphaned imports remain. When finishing, remove `continue-on-error` from the lint step in `backend-ci.yml` |
| T-19 | Dead code | Reviewer+Django | `BLOCKED` | pending decision no. 4. Includes `SubscriptionService.can_add_provider`, confirmed to have no callers in T-11 |
| T-20 | A single `_format_currency` | Django+Test | `PENDING` | — |
| T-21 | Database constraints | DB | `BLOCKED` | pending decision no. 8 |
| T-22 | Infra + docs | Infra+Lead | `BLOCKED` | pending decisions no. 5, 6, 7 |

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
- **INFRA-8** — the repository lives in `/mnt/d/...`, against §3 of the
  environment policy. Pending decision no. 9.
- **INFRA-2** — `requirements/production.txt` declares `gunicorn==27.0.1`, but
  **nothing installs it**: there is no `prod` target in the Dockerfile. Creating
  one is T-22.
- `.env.example` uses `SMTP_HOST`/`SMTP_PORT`, while `core/settings.py` reads
  `EMAIL_HOST`/`EMAIL_PORT`. The settings defaults happen to match the compose
  MailHog, so development works by accident. Left to T-22.
