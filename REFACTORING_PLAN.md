# REFACTORING_PLAN — Prioritized Migration Plan

> Derived from [`docs/audit/ENVIRONMENT_AUDIT.md`](docs/audit/ENVIRONMENT_AUDIT.md),
> [`docs/audit/DOCKER_AUDIT.md`](docs/audit/DOCKER_AUDIT.md) and
> [`docs/audit/CODEBASE_AUDIT.md`](docs/audit/CODEBASE_AUDIT.md).
> Target architecture: see [`ARCHITECTURE.md`](ARCHITECTURE.md) and the
> [ADRs](docs/adr/README.md) — **both already describe the real state and remain valid**.
>
> ✅ **F1 to F6 executed and validated** (T-01 … T-22). In F6, the items that
> depend on pending decisions (no. 1 and 3–10 in §7) were left untouched.
> Per-task state, before/after metrics and new findings:
> [`TASK_TRACKER.md`](TASK_TRACKER.md).
> Architectural decisions recorded in ADRs
> [0008](docs/adr/0008-chronological-ordering-by-derived-field.md) to
> [0015](docs/adr/0015-class-based-views-and-tested-openapi-schema.md).
>
> 🔎 **Post-F6 architecture review (§8):** backend items B-01 to B-03, B-05 and
> B-08 are ✅ done (ADRs 0015 and
> [0016](docs/adr/0016-business-rules-out-of-the-api-layer.md)). The **frontend** problems (FE-01 to FE-10) are recorded with
> evidence and a proposed phasing, and are **not authorized**.

## 1. Premise: complete, do not restructure

The audit concluded that the layered structure the refactoring prompt asks for
**already exists** in this backend (§0 of `CODEBASE_AUDIT.md`), with 7 ADRs and
documentation faithful to the code. A mass restructuring would produce churn,
invalidate the ADRs and risk API contracts that are in use, with no gain.

**That is why this plan does not create `config/settings/` up front, does not
rename apps and does not move `site_manage`/`users` into `apps/`.** It attacks,
in order of risk: broken environment → a test net around the calculation core →
fixing measured bugs → domain boundaries → API consistency → performance →
cleanup.

**Deliberate divergences from the prompt's target structure**, with
justification:

| Template item | Decision | Why |
|---|---|---|
| `apps/<domain>/` | **Do not adopt** | only 3 apps; moving them breaks imports, migrations (`app_label`) and every ADR, with no benefit |
| `config/settings/{base,dev,prod,test}.py` | **Adopt** (T-14) | `settings.py` is 411 lines with `if DEBUG` branches; the split has real value |
| `config/` replacing `core/` | **Do not rename** | `core` is the project package; renaming touches `DJANGO_SETTINGS_MODULE`, `wsgi`, `asgi`, the Dockerfile and compose for pure cosmetics |
| `common/` | **Do not create now** | `utils/` and `infrastructure/` already fill that role (ADR 0005); adding a third generic place makes it worse |
| a top-level `infrastructure/` | **Do not create** | it already exists **per app**, by the decision in ADR 0005 |
| `requirements/{base,dev,prod}.txt` | **Adopt** (T-05) | today `pytest`/`ruff`/`Faker` end up in the production image |
| Celery / Redis cache / pooling | **Do not introduce** | there is no load that justifies it. Redis already exists for pub/sub; there is no evidence that a queue or a cache is needed |

## 2. Phasing

| Phase | Goal | Tasks | Aggregate risk | State |
|---|---|---|---|---|
| **F1** | Unblock the environment and build a safety net | T-01 … T-05 | Low | ✅ done |
| **F2** | Fix measured bugs | T-06 … T-09 | **High** (touches data) | ✅ done |
| **F3** | Domain boundaries | T-10 … T-11 | Medium-high | ✅ done |
| **F4** | API and view consistency | T-12 … T-15 | Medium | ✅ done |
| **F5** | Performance | T-16 … T-17 | Low | ✅ done |
| **F6** | Cleanup and documentation | T-18 … T-22 | Low | ✅ done (items blocked by decisions excluded) |
| **F7** | Post-F6 review: backend API layer | B-01 … B-03, B-05, B-08 | Medium | ✅ done (§8.1) |
| **FE** | Post-F6 review: frontend architecture | FE-01 … FE-10 | Medium-high | **not authorized** (§8.2) |

Rule: **no phase starts before the previous one is green.** F2 onwards depends
on F1 because without CI and without calculation tests there is no way to prove
that nothing regressed.

---

## 3. Tasks

### PHASE 1 — Unblock and protect

---

#### T-01 🔴 Pass `SECRET_KEY` to the `backend` service

| | |
|---|---|
| **Today** | `docker-compose.yml` does not pass `SECRET_KEY`; no `env_file`. `docker compose up` → `ValueError` (verified) |
| **Target** | `env_file: .env` **or** `SECRET_KEY=${SECRET_KEY:?required}`; `cp .env.example .env` documented in the README as step 0 |
| **Files** | `docker-compose.yml`, `README.md`, `.env.example` |
| **Depends on** | — |
| **Risk** | **Low** |
| **Expected behaviour** | `docker compose up -d` brings the backend up; without the variable it fails with a clear message instead of a stacktrace |
| **Tests** | `docker compose up -d && docker compose exec backend python manage.py check` |
| **Rollback** | `git revert` (config only) |
| **Agent** | Infra |

---

#### T-02 🔴 Test suite for the calculation engine (`payroll_calculator`)

| | |
|---|---|
| **Today** | 782 LOC, 153 statements, **0%** coverage |
| **Target** | ≥ 90% coverage of the pure functions, with **expected values derived from the formulas documented** in `SPECTACULAR_SETTINGS` and `FLOW_AND_FEATURES.md`: `calculate_hourly_rate`, `calculate_advance`, `calculate_overtime_pay`, `calculate_holiday_pay`, `calculate_night_shift_premium`, `calculate_dsr`, `calculate_lateness_discount`, `calculate_absence_discount_per_day`, `calculate_transport_voucher`, `calculate_transport_voucher_refund`, `calculate_proportional_salary`, `calculate_worked_days`, `calculate_total_earnings`, `calculate_total_discounts`, `calculate_net_value`, `validate_input_data`, `calculate_full_payroll` |
| **Files** | **new** `site_manage/tests/test_payroll_calculator.py` |
| **Depends on** | — |
| **Risk** | **Low** (only adds tests) |
| **Expected behaviour** | **No production change.** It characterizes the current behaviour; if a test disagrees with the documented formula, **report it, do not "fix" it** — it may be a bug or a real rule |
| **Tests** | the task itself; `pytest --cov=site_manage.domain` |
| **Rollback** | delete the file |
| **Agent** | Test |

> ⚠️ **User decision required:** if a test reveals a divergence between the
> documented formula and the code, that changes amounts paid out. Only the
> business owner decides which one is right. I will not "fix" a calculation on
> my own.

---

#### T-03 🔴 `PayrollService` tests (transactions and the state machine)

| | |
|---|---|
| **Today** | 766 LOC, **13%** |
| **Target** | ≥ 80%: `create_payroll` (including the `unique_together` duplicate), `recalculate_payroll` (allowed fields, swapping a provider across companies), `close_payroll`/`mark_as_paid`/`reopen_payroll` (every valid and invalid transition), `_create_payroll_items`, atomicity |
| **Files** | **new** `site_manage/tests/test_payroll_service.py` |
| **Depends on** | T-02 |
| **Risk** | Low |
| **Tests** | `pytest --cov=site_manage.application.commands.payroll_service` |
| **Agent** | Test |

---

#### T-04 🔴 Backend CI

| | |
|---|---|
| **Today** | only `deploy-landing-page.yml`; nothing runs on PRs |
| **Target** | a workflow that runs, in a container, in this order: `manage.py check` → `makemigrations --check --dry-run` → `ruff check .` → `pytest` with a coverage gate. The initial gate sits at **46%** (the measured baseline) so as not to block, rising with T-02/T-03 |
| **Files** | **new** `.github/workflows/backend-ci.yml` |
| **Depends on** | T-01 |
| **Risk** | Low |
| **Tests** | a red/green test PR |
| **Agent** | Infra |

---

#### T-05 🟠 Split requirements and pin dependencies

| | |
|---|---|
| **Today** | a single `requirements.txt` with `pytest`, `ruff`, `factory-boy`, `Faker` inside; the top is unpinned (`Django>=5.0`) |
| **Target** | `requirements/{base,development,production}.txt`; versions **pinned to the ones already installed and tested** (Django 5.2.20 and so on) — no upgrade; `gunicorn` in `production.txt` |
| **Files** | `requirements/` (new), `payroll-backend/Dockerfile`, `docker-compose*.yml` |
| **Depends on** | T-04 |
| **Risk** | Medium — it touches the build |
| **Expected behaviour** | the same versions as today, now deterministic |
| **Rollback** | restore `requirements.txt` |
| **Agent** | Infra |

> **Rule respected:** architectural refactoring ≠ framework upgrade. Pin to the
> **current** versions; no major changes here.

---

### PHASE 2 — Measured bugs

---

#### T-06 🟠 Chronological ordering of `reference_month` (H8)

| | |
|---|---|
| **Today** | a `CharField("MM/YYYY")` sorted as text → `['12/2025','11/2025','02/2026','01/2026']` (measured) |
| **Target** | correct chronological ordering in every payroll listing |
| **Options** | **(A)** a derived, indexed `reference_date = DateField` populated by a data migration and used in `ordering`, leaving `reference_month` untouched in the API — **recommended**. **(B)** `ordering` with `Substr`/`Cast` — no migration, but it ignores indexes. **(C)** change the field's type — **rejected**: it breaks the API contract |
| **Files** | `site_manage/infrastructure/models.py`, a new migration + data migration, `site_manage/application/queries/selectors.py`, `site_manage/api/views.py` |
| **Depends on** | T-02, T-03, T-04 |
| **Risk** | 🔴 **High** — it changes the schema and the order of a response |
| **Schema change (mandatory justification)** | *Why:* the ordering is wrong today. *Rows affected:* every `Payroll`. *Data migration:* **yes**, derive `reference_date` from `reference_month`. *Rollback:* a reversible migration that drops the column; `reference_month` is never touched |
| **Tests** | a regression test with months crossing a year boundary; verify that the API **payload** does not change |
| **Agent** | DB + Django |

> **User decision required:** the order of the listings **will change** (it is
> wrong today). It is a visible behaviour change, even though it is a fix.

---

#### T-07 🟠 Remove the write during a read in `math_template_list()` (H6)

| | |
|---|---|
| **Today** | the selector calls `create()` on a `GET` (measured 0→1); the logic is duplicated in `payroll_service._calculate_payroll_values` |
| **Target** | the default template is guaranteed by a **data migration** (plus `populate_db`); the selector becomes a pure read again; the service reads without creating |
| **Files** | `site_manage/application/queries/selectors.py`, `site_manage/application/commands/payroll_service.py`, a new data migration, `populate_db.py` |
| **Depends on** | T-02, T-04 |
| **Risk** | Medium |
| **Schema change** | none; only an **idempotent insert** of 1 configuration row |
| **Expected behaviour** | `GET /users/math-templates/` creates nothing any more; the response is identical on an already seeded database |
| **Tests** | a count before/after a `GET`; a concurrency test |
| **Agent** | Django + DB |

---

#### T-08 🟠 Stop leaking exception text in a 500 (H7)

| | |
|---|---|
| **Today** | `except Exception as e: return Response({"error": str(e)}, 500)` in 3 export/report/e-mail views, with no logging |
| **Target** | let the exception propagate to `core.exceptions.custom_exception_handler` (which already logs with `exc_info` and returns a clean envelope), or catch a **specific** exception and log it |
| **Files** | `site_manage/api/views.py` |
| **Depends on** | T-04 |
| **Risk** | Low-medium — it changes the **body** of 500 responses |
| **Expected behaviour** | a 500 now carries the standard envelope. The success path is unchanged |
| **Tests** | force a failure in `ExcelService` and assert the envelope plus the absence of internal detail |
| **Agent** | Django + Security |

---

#### T-09 🟡 Timezone-aware dates

| | |
|---|---|
| **Today** | naive `datetime.now()` in `site_manage/api/views.py:723` and `report_service.py:27`, with `USE_TZ=True` |
| **Target** | `django.utils.timezone.localdate()` / `localtime()` |
| **Risk** | Low (period filters shift at the day boundary — that is the fix) |
| **Tests** | freeze time near midnight and assert the window |
| **Agent** | Django |

---

### PHASE 3 — Domain boundaries

---

#### T-10 🟠 Move payroll templates and configuration to the domain owner (H1)

| | |
|---|---|
| **Today** | `PayrollMathTemplate` and `PayrollConfiguration` are `site_manage` models, but the views/routes live in `users/api/` under `/users/math-templates/` and `/users/payroll-configs/`. `users/api/views.py` imports `site_manage` serializers, selectors and models directly |
| **Target** | the views/serializers move to `site_manage/api/`; **the URLs stay at `/users/...`** (contract preserved), simply pointing at the real views through an `include` |
| **Files** | `users/api/views.py` (−~250 LOC), `users/api/urls.py`, `site_manage/api/views.py`, `site_manage/api/urls.py` |
| **Depends on** | T-04, T-07 |
| **Risk** | Medium-high — it touches routing |
| **Expected behaviour** | **the same URLs, the same payloads, the same permissions (`IsSuperAdmin`), the same statuses.** Zero observable change |
| **Tests** | per-endpoint contract tests **before** the move (characterization), re-run afterwards |
| **Rollback** | an atomic revert |
| **Agent** | Domain + Django |

---

#### T-11 🟠 Eliminate the `users` ↔ `site_manage` circular dependency

| | |
|---|---|
| **Today** | `users/integration.py:18` imports `site_manage.integration` **inside the function** to escape the cycle; `users/application/queries/selectors.py` imports from both `integration` modules |
| **Target** | one direction only. `super_admin_stats` **composes** in the caller (or receives the provider total by injection), instead of `users` calling `site_manage` which calls `users`. Every module import at the top; no defensive late import |
| **Files** | `users/integration.py`, `users/application/queries/selectors.py`, `site_manage/integration.py`, `users/api/views.py` |
| **Depends on** | T-10 |
| **Risk** | Medium |
| **Expected behaviour** | `GET /users/super-admin/stats/` returns exactly the same 5 keys and values |
| **Tests** | an endpoint contract test; a check that no late import remains |
| **Agent** | Domain |

---

### PHASE 4 — API and views

---

#### T-12 🟠 Unify the error envelope (H4)

| | |
|---|---|
| **Today** | ~25 views return raw `{"error": "..."}` / `{"detail": "..."}` / `serializer.errors`, outside the `core/exceptions.py` envelope |
| **Target** | views **raise** DRF exceptions (`ValidationError`, `PermissionDenied`, `NotFound`, mapped domain exceptions) and the global handler formats them. A single contract |
| **Files** | `site_manage/api/views.py`, `users/api/views.py`, `core/exceptions.py` |
| **Depends on** | T-04, T-08 |
| **Risk** | 🔴 **High** — it **changes error response bodies**, which the frontend parses |
| **Expected behaviour** | **identical** HTTP statuses; the error body becomes the envelope everywhere. The frontend already parses that envelope (commit `c1d2692`), but the ad-hoc paths need to be checked one by one |
| **Tests** | a per-endpoint error contract test, **before** and after |
| **Agent** | API + Django |

> **User decision required:** this is the only task that changes the API
> contract deliberately. The conservative alternative: unify only where the
> frontend already expects the envelope and leave the rest, accepting the
> inconsistency.

---

#### T-13 🟠 Convert hand-written CRUD into DRF generics (H2)

| | |
|---|---|
| **Today** | ~12 `APIView`s with hand-written `get/put/patch/delete`; manual pagination in 8; filters reimplemented; 86 schema warnings |
| **Target** | `ListCreateAPIView` / `RetrieveUpdateDestroyAPIView` with `serializer_class`, `get_queryset()` delegating to the selector, `filterset_fields`, `ordering_fields`. Domain actions (`transition`, `calculate`, `bulk-vt-fare`, exports) **stay** explicit `APIView`s |
| **Files** | `users/api/views.py`, `site_manage/api/views.py` |
| **Depends on** | T-10, T-12 |
| **Risk** | Medium-high |
| **Expected behaviour** | the same URLs, methods, permissions, shapes and pagination. A side benefit: `check --deploy` drops from 88 to about 2 issues and the OpenAPI schema becomes usable |
| **Tests** | per-endpoint contract; `manage.py spectacular --validate`; a warning count before/after |
| **Agent** | API + Django |

---

#### T-14 🟡 Split `settings.py` into a package

| | |
|---|---|
| **Today** | `core/settings.py`, 411 lines, with `if DEBUG` branches |
| **Target** | `core/settings/{__init__,base,development,production,test}.py`; `DJANGO_SETTINGS_MODULE` per environment. **`core` is not renamed to `config`** |
| **Files** | `core/settings/` (new), `manage.py`, `wsgi.py`, `asgi.py`, `pytest.ini`, `Dockerfile`, `docker-compose*.yml` |
| **Depends on** | T-04, T-05 |
| **Risk** | Medium — it touches every entry point |
| **Expected behaviour** | identical effective values per environment |
| **Tests** | `check` + `check --deploy` + the suite on each settings module; a diff of the effective settings |
| **Agent** | Infra + Django |

---

#### T-15 🟡 Fix the misleading published API description

| | |
|---|---|
| **Today** | `SPECTACULAR_SETTINGS["DESCRIPTION"]` publishes *"Authentication will be implemented in a future phase. For now, every endpoint is open"* — which is false |
| **Target** | document the real scheme: JWT via httpOnly cookie or header, roles, throttling |
| **Risk** | None (text) |
| **Agent** | API |

---

### PHASE 5 — Performance

---

#### T-16 🟠 Fix the N+1 on `/users/companies/` (H5)

| | |
|---|---|
| **Today** | **32 queries for 10 rows** (measured) — 3 `SerializerMethodField`s per row |
| **Target** | `annotate(Count)` + `select_related("subscription")` in the selector; the serializer reads the annotated fields. Goal: **≤ 4 queries** regardless of the number of rows |
| **Files** | `users/application/queries/selectors.py`, `users/api/serializers.py` |
| **Depends on** | T-04 |
| **Risk** | Low-medium |
| **Expected behaviour** | a **byte-for-byte identical payload** (`admin_count`, `provider_count`, `subscription_end_date` with the same values) |
| **Tests** | `django_assert_num_queries` with 10 and 50 companies; a payload diff before/after |
| **Agent** | Performance + DB |

---

#### T-17 🟡 Dashboard and stats

| | |
|---|---|
| **Today** | `DashboardView` has ~130 LOC of aggregation and `Payroll.objects` straight in the view (H3); `/payrolls/stats/` does 3 `COUNT`s |
| **Target** | move the aggregation into `dashboard_stats_for_company` / a new selector; `stats` with conditional aggregation (1 query) |
| **Files** | `site_manage/api/views.py`, `site_manage/application/queries/selectors.py` |
| **Depends on** | T-09, T-16 |
| **Risk** | Medium — the dashboard response is rich and the frontend depends on it |
| **Expected behaviour** | **identical `monthly_aggregation`, `trends`, `stats`, `recent_activity`** |
| **Tests** | a dashboard payload snapshot before/after; a query count |
| **Agent** | Performance + Django |

---

### PHASE 6 — Cleanup and documentation

---

#### T-18 🟡 Clear the lint and the local imports (M5)

22 findings (11 F401, 6 F811, 4 E402, 1 F841) plus 34 imports inside functions.
Hoist the imports, remove the dead ones. **Depends on T-11** (some local imports
exist because of the cycle). Low risk; a CI gate afterwards. *Agent: Django.*

---

#### T-19 🟡 Remove dead code (M4)

`Payroll.save()`/`Subscription.save()` that only call `super()`; the
`require_role`/`*_only` decorators, never used; the `users/api/permissions.py`
shim; the unreachable `SUPER_ADMIN` branch in provider-create. Replace role
string literals with `UserRole.*` (~15 places) and remove the inline role checks
that are redundant with `permission_classes` (M3).

> **User decision required:** the `Payment` model + `PaymentSerializer` +
> `/receipt/<pk>/` have no creation path in the API (admin only). Removing them
> loses functionality — it **requires explicit approval** (rule 9). Until then,
> they stay. The same goes for `absence_hours` and `vt_discount`, marked
> `DEPRECATED` but still read by the calculator.

*Risk: low (except where approval is required). Agent: Reviewer + Django.*

---

#### T-20 🟡 De-duplicate `_format_currency` (M6)

3 implementations → `site_manage/application/commands/_formatting.py`.
Prerequisite: characterization tests for CSV/XLSX/report (**0%** today),
otherwise there is no way to prove the output did not change.
*Agent: Django + Test.*

---

#### T-21 🟠 Database constraints for monetary invariants (M8)

`CHECK` constraints for non-negativity on monetary values and a 0–100 range on
percentages. **It requires auditing the existing data first** — if any row
violates them, the migration fails.

> **Schema change — justification:** *Why:* `bulk-vt-fare` uses `.update()`,
> which does not run validators; the database accepts invalid values.
> *Rows affected:* to be checked first. *Data migration:* only if invalid data
> exists — and then the fix is a **business decision**, not mine.
> *Rollback:* a reversible migration that drops the constraints.
> **Do not execute without approval.** *Agent: DB.*

---

#### T-22 🟡 Residual infrastructure and documentation

- Close the deprecation window for `close/`/`mark-as-paid/`/`reopen/` (M6) — **needs a date decided by the user**.
- Paginate `CompanyAdminsAPIView` and `CompanyProvidersAPIView` (M7) — ⚠️ **it changes the shape**: array → paginated envelope. Requires approval.
- INFRA-2 (a `prod` target + gunicorn + collectstatic), INFRA-4 (multi-stage),
  INFRA-5 (`.dockerignore`), INFRA-6 (healthcheck/restart), INFRA-7
  (`recreate_db.sh`), INFRA-9 (nginx), INFRA-10 (unpublish artifacts).
- Mitigate CSRF in the cookie-based flow (M1) — **the user's architectural decision**.
- Update `ARCHITECTURE.md`, write a new ADR for each decision in this list, and
  `docs/{architecture,development,api,database}/` per §8 of the policy.

---

## 4. TASK_TRACKER

> **The table below is the original plan, frozen. Every task is now
> COMPLETED** (T-19/T-22 partially, because of the decisions in §7).
> **Extracted into [`TASK_TRACKER.md`](TASK_TRACKER.md)** at the F1–F3
> authorization, as foreseen here. The table below remains as a record of the
> original plan; the real state, the before/after metrics and the new findings
> live in that file.

| ID | Task | Agent | Status | Risk | Validation |
|---|---|---|---|---|---|
| T-01 | `SECRET_KEY` in compose | Infra | PENDING | Low | `up` + `check` |
| T-02 | Calculator tests | Test | PENDING | Low | `--cov` ≥ 90% domain |
| T-03 | `PayrollService` tests | Test | PENDING | Low | `--cov` ≥ 80% |
| T-04 | Backend CI | Infra | PENDING | Low | a red/green PR |
| T-05 | `requirements/` + pins | Infra | PENDING | Medium | build + suite |
| T-06 | `reference_month` ordering | DB+Django | PENDING | **High** | cross-year regression + payload |
| T-07 | No more writes on reads | Django+DB | PENDING | Medium | a count on a `GET` |
| T-08 | No exception leak in a 500 | Django+Sec | PENDING | Medium | the envelope on failure |
| T-09 | Timezone-aware dates | Django | PENDING | Low | frozen time |
| T-10 | Config/templates to their owner | Domain+Django | PENDING | Medium-high | per-endpoint contract |
| T-11 | End of the import cycle | Domain | PENDING | Medium | the `stats` contract |
| T-12 | A single error envelope | API+Django | PENDING | **High** | error contract |
| T-13 | DRF generics | API+Django | PENDING | Medium-high | `spectacular --validate` |
| T-14 | Settings package | Infra+Django | PENDING | Medium | `check --deploy` per env |
| T-15 | API description | API | PENDING | None | review |
| T-16 | N+1 on companies | Perf+DB | PENDING | Low-medium | `assert_num_queries` ≤ 4 |
| T-17 | Dashboard/stats | Perf+Django | PENDING | Medium | payload snapshot |
| T-18 | Zero lint findings | Django | PENDING | Low | a clean `ruff check .` |
| T-19 | Dead code | Reviewer+Django | PENDING | Low | the suite |
| T-20 | A single `_format_currency` | Django+Test | PENDING | Low | identical output |
| T-21 | Database constraints | DB | PENDING | **High** | a data audit |
| T-22 | Infra + docs | Infra+Lead | PENDING | Low | the §11 checklist |

Possible statuses: `PENDING` · `ANALYZING` · `IN_PROGRESS` · `BLOCKED` ·
`REVIEW` · `VALIDATED` · `COMPLETED`.

## 5. File ownership (conflict avoidance)

One file, one owner at a time. The contended files and their mandatory order:

| File | Tasks that touch it | Imposed order |
|---|---|---|
| `users/api/views.py` | T-10, T-11, T-12, T-13, T-18, T-19 | T-10 → T-11 → T-12 → T-13 → T-18/19 |
| `site_manage/api/views.py` | T-06, T-08, T-10, T-12, T-13, T-17, T-18 | T-08 → T-06 → T-10 → T-12 → T-13 → T-17 → T-18 |
| `core/settings.py` | T-05, T-14, T-15 | T-05 → T-14 → T-15 |
| `docker-compose.yml` | T-01, T-05, T-14, T-22 | T-01 → T-05 → T-14 → T-22 |
| `selectors.py` (both) | T-07, T-11, T-16, T-17, T-18 | T-07 → T-11 → T-16 → T-17 → T-18 |
| `infrastructure/models.py` | T-06, T-19, T-21 | T-06 → T-21 → T-19 |

Exclusive owner of the `Dockerfile`, `docker-compose*.yml`, networks, volumes,
entrypoints and environment templates: **Lead/Infra** (policy §10).

Where the environment supports it, each F2+ task goes on its own branch
(`refactor/t-06-…`), with a reviewed PR. A branch
`refactor/structure-and-architecture` already exists — check it before opening
new ones.

## 6. Definition of Done, per task

- [ ] Characterization tests written **before** the change, whenever it touches existing behaviour
- [ ] The full suite green in a container
- [ ] `manage.py check` and `makemigrations --check --dry-run` clean
- [ ] `ruff check .` with no regression
- [ ] API contracts verified (status, shape, permissions) or the change documented and **approved**
- [ ] No new circular dependency
- [ ] Query count measured when the task is about performance
- [ ] An ADR written for architectural decisions
- [ ] `ARCHITECTURE.md` and `TASK_TRACKER.md` updated
- [ ] An independent review approved

## 7. Pending user decisions (they block tasks)

| # | Decision | Blocks |
|---|---|---|
| 1 | **5 real divergences found** (N-1 to N-4 and N-7 in `TASK_TRACKER.md`): the night-shift premium, business days for mid-month hiring, the R$ 4.60 transport voucher with the voucher disabled, the 500 when supplying a hiring date with an advance already paid, and **a negative net value when the discounts exceed the earnings** (N-7, found in T-21). All locked by tests, **none fixed** | — (T-02/T-03/T-21 are done) |
| 2 | ~~Accept the change in listing order~~ — **decided** with the F2 authorization; applied in T-06 | — |
| 3 | Unify the error envelope (it changes error response bodies) | T-12 |
| 4 | Remove `Payment` / `/receipt/` and the `DEPRECATED` fields | T-19 |
| 5 | The closing date for the transition routes' deprecation window | T-22 |
| 6 | Paginate `companies/<pk>/admins` and `/providers` (array → envelope) | T-22 |
| 7 | The CSRF strategy for the cookie-based flow | T-22 |
| 8 | ~~Database constraints and how to handle data that is already invalid~~: audit found **0** invalid rows; constraints applied (0009), except `net_value`, which moved to N-7 (decision no. 1) | — |
| 9 | ~~Move the repository to `~/projects` on the WSL2 filesystem~~: the repository already lives at `~/Estudos/quitto`, on the Linux filesystem | — |
| 10 | The e-mail worker: bring it into the repo, declare it in compose, or document it as external | C4 |
| 11 | **FE-01:** how the payroll form preview gets the rates. Either it reads the company configuration, or the backend offers a simulation endpoint that runs `payroll_calculator` without saving (recommended: a single source of truth) | FE-01 |
| 12 | **B-07:** `SubscriptionSerializer.status_display` returns Portuguese literals (`"Ativa"`, `"Inativa"`, `"Expirada"`) that the frontend renders as-is. Switching to a status code plus i18n changes the API contract | B-07 |
| 13 | Authorize the frontend phase (FE-A to FE-D in §8.2) | FE-01 … FE-10 |

## 8. Post-F6 architecture review (2026-12-09)

A review of both codebases after F6, based on measurements: `grep`/`wc` over
the code, the test and coverage runs, and `manage.py spectacular`. Each finding
cites where it can be checked. Backend items are numbered **B-xx** and frontend
items **FE-xx**, so they cannot be confused with the plan's phases F1–F6.

**Verdict:** backend 8/10. Its layering is real and **enforced by tests**
(dependency direction, late imports, read-only selectors, the error contract
and now the OpenAPI schema). Frontend 5.5/10. The feature-first layout and the
HTTP isolation are sound, but **nothing enforces the boundaries**, the
dependency direction between `shared/` and `features/` is inverted, and one
business rule (the payroll calculation) is duplicated and diverges from the
backend.

### 8.1 Backend

| ID | Problem | Evidence (before) | Status |
|---|---|---|---|
| B-01 | ORM access in the API layer, bypassing the selectors | 14 sites: `Provider.objects.get` in calculate, `Payment.objects` in receipt, `queryset = X.objects.all()` in 3 detail views, `User.objects` in `RegisterSerializer`, `get_object_or_404(Company/Subscription)` ×8 | ✅ **Done**: 0 sites. New selectors `provider_exists`, `payment_get_for_company`, `subscription_get_by_id`, `user_email_exists`. The 403/404 distinction and the 404 bodies are preserved (ADR 0015) |
| B-02 | `users/api/views.py` mixed serializers, throttles and function views | 3 serializers, 4 throttle classes (a custom `FunctionScopedRateThrottle`) and 7 `@api_view` functions in one 671-line file | ✅ **Done**: serializers moved to `api/serializers.py`; the 7 functions are now `APIView`s with `throttle_scope` on the global `ScopedRateThrottle`; the custom throttles were deleted. URLs, names, statuses, cookies and rate limits are unchanged |
| B-03 | Unusable OpenAPI schema | `spectacular`: 75 warnings / 112 errors; `check --deploy`: 80 issues | ✅ **Done**: **0 / 0**; `check --deploy`: **2** (W004 HSTS opt-in, W009 CI dummy key). `@extend_schema` on every action view, a JWT cookie+Bearer auth extension, typed method fields. Locked by `core/tests/test_openapi_schema.py` (`--fail-on-warn`) |
| B-04 | `payroll_service.py` is 738 lines and resolves the configuration (company → template → default) in 3 near-identical branches | `payroll_service.py:103`, `:125`, `:140` | Open. Low risk; extract one `resolve_payroll_rules()` helper, behind the existing 99% coverage |
| B-05 | `ConflictError` is declared in a views module instead of `core/exceptions.py` | `site_manage/api/views.py` | ✅ **Done**: moved to `core/exceptions.py` as part of B-08 |
| B-06 | 7 business-rule divergences (N-1 to N-7) | `TASK_TRACKER.md` | Open. Decision no. 1 |
| B-07 | Portuguese literals in an API field (`status_display`: `"Ativa"`/`"Inativa"`/`"Expirada"`), against ADR 0011 | `users/domain/subscription.py` (since B-08; formerly `get_status_display`), rendered by `Subscriptions.tsx` and `CompanySubscription.tsx` | Open. Decision no. 12 (contract change) |
| B-08 | Business rules, writes and queries still in the API layer; an ADR 0009 violation in `users/application` | (1) 8 rules in views: plan limit, bulk VT `UPDATE` + `transaction.atomic`, DRAFT-only delete, default-template immutability, company 1 undeletable, approve/reject + notify, reset-token encrypt + publish, dashboard period parsing. (2) `.filter()` in 3 `get_queryset()`s and the company drill-down; `refresh_from_db()` in a view. (3) Counting queries in `CompanySerializer`. (4) `company_manager.py` imported `site_manage.integration`. (5) Both `integration.py` modules ran ORM code | ✅ **Done** (ADR 0016): rules in commands that raise domain exceptions (`ProviderService`, `PayrollService.delete_payroll`, `PayrollConfigService.update/delete_template` and `ensure_default_config`, `CompanyManager.delete_company` and `*_and_notify`, `UserService.send_password_reset`); pure rules in `domain/` (`periods.py`, `subscription.py`); filters in selectors; the payroll-config provisioner **injected** into `CompanyManager`; `integration.py` modules only delegate. Guards: the view scan also forbids `.filter`/`.update`/`.delete()`/`transaction`; the new AST test `test_layer_boundaries.py` covers serializers, the users inner layers and integration modules |

Validation of B-01 to B-03: 34 characterization tests were written **before**
the change and green against the old code (`users/tests/test_auth_views_contract.py`,
`site_manage/tests/test_api_reads_through_selectors.py`), then re-run unchanged.
Full suite: **438 passed**, coverage **88%**. `check`, `makemigrations --check`
and `ruff` are clean. On the dev stack, `/api/schema/` and `/api/docs/` return
200 and the auth routes keep their statuses (401/405/200).

Validation of B-08: 40 more characterization tests
(`site_manage/tests/test_business_rules_out_of_views.py`,
`users/tests/test_business_rules_out_of_views.py`) were written first and ran
green against the old code: VT bulk validation and tenant isolation, plan
limit, provider/payroll filters and ordering, DRAFT-only delete (204/409/404),
default-template 403s, company 1 403, approve/reject/toggle (notify called;
notify before delete), register provisioning config + trial, status labels,
Super Admin stats, dashboard range and the 400 for a bad date. Full suite:
**504 passed**, coverage **91%**; `check`, `makemigrations --check`, `ruff` and
the schema check are clean.

### 8.2 Frontend (`payroll-frontend`): findings, **not authorized**

Context: the frontend audit ([`docs/audit/FRONTEND_AUDIT.md`](docs/audit/FRONTEND_AUDIT.md))
and its execution ([`docs/audit/FRONTEND_REFACTOR_F1-F5.md`](docs/audit/FRONTEND_REFACTOR_F1-F5.md))
fixed lint (398 → 0), `as any` (13 → 0), accessibility and the page shell. Its
own F6 (architecture and performance) and F7 (landing page) were left out. The
items below are the current state, re-measured on 2026-12-09.

Already sound, and worth keeping: feature-first folders (`admin`, `auth`,
`dashboard`, `payroll`, `providers`, `reports`, `settings`), each with its own
`api/` module. Only those modules and `shared/api/client.ts` talk HTTP. Query
keys are centralized in `shared/api/queryKeys.ts`. ESLint reports 0 problems.
No Portuguese literals appear in `.tsx` (the i18n contract holds).

| ID | Problem | Evidence | Impact | Proposal | Risk |
|---|---|---|---|---|---|
| **FE-01** | **The payroll calculation is duplicated on the client and diverges.** The form preview hardcodes the overtime/holiday/night multipliers (1.5 / 2 / 1.2). The backend reads them from the company's `PayrollConfiguration`, so with a custom configuration the preview shows one amount and the saved payroll another. It also re-implements DSR, lateness, absences and the voucher, so every rule change (N-1 to N-7) has to be made twice | `src/features/payroll/calculations/payrollCalculations.ts:19-21` vs `payroll_service.py:103` | **High**: users see a wrong money figure before saving | A single source of truth: a backend simulation endpoint (runs `calculate_full_payroll`, saves nothing) called with a debounce, **or** at least feed the preview from the company configuration. Decision no. 11 | Medium |
| **FE-02** | **`shared/` depends on `features/` (inverted direction), including a cycle.** There are 10 imports from `shared` into `features`. `PayrollFormDialog` imports 4 components plus the calculation from `features/payroll`, and those import the `PayrollFormInputs` type back from the dialog | `shared/components/dialogs/PayrollFormDialog.tsx:28-32` ↔ `features/payroll/components/*`, `features/payroll/calculations/payrollCalculations.ts:2` | High: `shared` can no longer be reused or tested on its own | Move the dialog, its sections and its types into `features/payroll`. `shared` must import nothing from `features` | Medium |
| **FE-03** | **Single-feature domain components live in `shared/`** | `PayrollFormDialog`, `PayrollDetailDialog`, `PayrollFilters`, `PayrollStats` (used only by `features/payroll/pages/Payrolls.tsx`) and `ProviderDialog` (only `features/providers/pages/Providers.tsx`) | Medium: `shared/` grows into a dumping ground (it already has the 3 biggest dialogs: 502, 473 and 305 lines) | Move each one into its feature. Same move as FE-02 | Low |
| **FE-04** | **Auth is used as app infrastructure but lives inside a feature** | `useAuth` from `features/auth/context/AuthContext` is imported by `shared/layouts/MainLayout.tsx:26`, `shared/components/sidebar/SidebarContent.tsx:23` and `shared/components/routing/ProtectedRoute.tsx:4` | Medium: it is the main reason `shared` depends on `features` | Move the session context to an app-level module (e.g. `src/app/` or `shared/auth/`). Keep the login, register and reset pages in `features/auth` | Medium |
| **FE-05** | **Features import each other's internals** | `payroll → providers` (`Payrolls.tsx:35`), `providers → payroll` (`ProviderPayments.tsx:27`), `reports → dashboard` (`Reports.tsx:22`), `settings → providers` (`Settings.tsx:27`) | Low-medium: a 2-way `payroll ↔ providers` coupling | Each feature exposes a public `index.ts`, and others import only from it. Or move the shared API calls to `shared/api` | Low |
| **FE-06** | **No lint rule enforces boundaries.** This is the main difference from the backend, where AST tests lock the direction | `eslint.config.js` has no `no-restricted-imports`, boundaries or import cycle rule | Medium: FE-02 to FE-05 will regrow after a cleanup | Add `no-restricted-imports` (block `src/features/*` from `shared/`, and feature-to-feature imports except through `index.ts`), plus `import/no-cycle`. Enable it **after** FE-02 to FE-05 so it starts green | Low |
| **FE-07** | **Inconsistent data-access pattern** | `dashboard` has `hooks/useDashboardData.ts`, but `Payrolls.tsx` holds 7 `useQuery`/`useMutation` calls inline, `CompanyConfig.tsx` 5 and `MathTemplateManager.tsx` 4 | Medium: pages of 300–460 lines mix server state and rendering, and are hard to test | One `hooks/` folder per feature (`usePayrolls`, `usePayrollTransitions`, …). Pages only compose | Low-medium |
| **FE-08** | **No code splitting** | 0 `lazy(` in `src/`; a single bundle of **3,043 kB** (gzip 716 kB) per `FRONTEND_REFACTOR_F1-F5.md` §1 | Medium: the login screen downloads the super-admin pages, ApexCharts and `date-holidays` | `React.lazy` + `Suspense` per route in `App.tsx` (29 `<Route>`s); `manualChunks` for charts | Low |
| **FE-09** | **A thin safety net for refactoring** | Coverage 10.5% statements (thresholds 10/12/4/9 in `vitest.config.ts`); 115 tests in 7 files | **High for FE-01 to FE-07**: moving the payroll dialog today is only checked by a build and a few component tests | Characterization tests for the payroll form, filters and transitions **before** FE-02/03/07, then raise the thresholds | Low |
| **FE-10** | **Two landing pages** | `src/shared/pages/LandingPage.tsx` (625 lines, served by the app at `/landing`) and the `payroll-landing-page` package (served by nginx at `/`) | Low: divergent copy, double maintenance | Product decision (the audit's open F7): keep one | Low |

Smaller notes: `shared/types/index.ts` centralizes 23 domain types for every
feature, which is better split per feature as part of FE-02/03. The 5 orphaned
`error.payroll_*_admin_only` i18n keys from T-19 can go in the same pass.

#### Proposed phasing (awaits authorization, decision no. 13)

| Phase | Items | Goal | Gate |
|---|---|---|---|
| **FE-A** | FE-09 | Characterization tests for the payroll and providers screens (form, preview, filters, transitions), then raise the coverage thresholds | The tests pass against the current code |
| **FE-B** | FE-01 | One source of truth for the preview (after decision no. 11) | Preview = saved payroll, for default **and** custom configurations |
| **FE-C** | FE-02, FE-03, FE-04, FE-05, FE-07 | Fix the dependency direction: domain components into their features, session context at app level, public `index.ts` per feature, data hooks per feature | 0 imports from `shared` into `features`; FE-A suite still green |
| **FE-D** | FE-06, FE-08, FE-10 | Lock the boundaries in lint, code-split the routes, decide on the landing page | `npm run lint` green with the new rules; the initial chunk measurably smaller than 3,043 kB |

Order rationale: FE-A first, for the same reason F1 came first in the backend.
FE-B before FE-C, so the payroll dialog is moved once, already without the
duplicated rule.
