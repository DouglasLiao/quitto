# Backlog: open decisions and known divergences

Everything here is **open**. Finished work is recorded in the
[ADRs](adr/README.md) (0008–0017 cover the 2026-12 refactor, phases F1–F7) and
in the git history: the original audits, the refactoring plan and the task
tracker were removed once their content was either done or moved here.

## 1. Decisions waiting on the product owner

| # | Decision | Unblocks |
|---|---|---|
| D1 | What to do with the business-rule divergences N-1 to N-7 (§2). Each one changes money that is paid out | N-1 … N-7 |
| D2 | Remove `Payment`, `/receipt/<pk>/` and the deprecated fields `absence_hours`, `vt_discount` | dead-code cleanup |
| D3 | A removal date for the transition routes `close/`, `mark-as-paid/`, `reopen/` (replaced by `transition/`) | route cleanup |
| D4 | Paginate `companies/<pk>/admins` and `companies/<pk>/providers` (array → envelope, a contract change) | — |
| D5 | CSRF strategy for the cookie-based JWT flow | — |
| D6 | The password-reset e-mail worker: bring it into the repo, declare it in compose, or document it as external (§4, C4) | C4 |
| D7 | How the payroll form preview gets its rates: read the company configuration, or a backend simulation endpoint (recommended: a single source of truth) | FE-01 |
| D8 | `SubscriptionSerializer.status_display` returns Portuguese literals (`"Ativa"`, `"Inativa"`, `"Expirada"`); switching to a code plus i18n changes the contract (B-07, against ADR 0011) | B-07 |
| D9 | Authorize the frontend phases FE-A … FE-D (§3) | FE-01 … FE-10 |

## 2. Business-rule divergences (locked by tests, not fixed)

Each test states the current behaviour on purpose. Fixing one means changing
the test together with the rule, after D1.

| # | Where | What | Locking test |
|---|---|---|---|
| N-1 | `payroll_calculator.calculate_night_shift_premium` | The 1.20 multiplier pays the **whole** hour at 1.2×, not a 20 % premium on top of hours already in the monthly workload | `test_night_shift_formula_hours_x_rate_x_multiplier` |
| N-2 | `payroll_calculator.calculate_worked_days` | Mid-month hiring is prorated over business days (10 for a 20/01 hiring) while the docstring says 12; this also scales the transport voucher | `test_worked_days_mid_month_hiring_is_prorated_over_business_days` |
| N-3 | `PayrollService.create_payroll` + `vt_discount` | A provider with `vt_enabled=False` still loses one fare a month (the "legacy manual voucher" path) | `test_create_payroll_without_voucher_still_charges_a_single_fare` |
| N-4 | `PayrollService._calculate_payroll_values` | A hiring date on a payroll that already has an advance pushes the advance above 100 % of the base; now a 400 `InvalidPayrollInputError` (was a 500), but such a payroll still cannot exist | `test_recalculate_with_hired_date_breaks_when_the_advance_exceeds_the_base` |
| N-5 | `POST /users/payroll-configs/` | Unreachable: `company` is read-only in the serializer, so the insert has no company. Only `apply-template/` works | `test_creating_a_config_with_post_is_broken_today` |
| N-6 | `calculate_month_days` docstring | The example says `(25, 6)` for 01/2026; the code correctly returns `(26, 5)` | `test_worked_days_full_month_without_absences` |
| N-7 | `calculate_net_value` + `Payroll` | Discounts can exceed earnings, so `net_value` is saved negative. Allow it, clamp to 0, or reject with a 400? (ADR 0013) | `test_payroll_with_discounts_above_earnings_is_created_with_negative_net` |

## 3. Frontend architecture (`payroll-frontend`), not authorized

The backend locks its boundaries with AST tests. The frontend does not, and it
has drifted. Measured on 2026-12-09.

| ID | Problem | Evidence | Proposal |
|---|---|---|---|
| FE-01 | The payroll calculation is duplicated on the client and diverges: the preview hardcodes 1.5 / 2 / 1.2, the backend reads the company configuration | `features/payroll/calculations/payrollCalculations.ts` vs `PayrollService._resolve_multipliers` | One source of truth (D7) |
| FE-02 | `shared/` imports `features/` (10 imports, one cycle through `PayrollFormDialog`) | `shared/components/dialogs/PayrollFormDialog.tsx` ↔ `features/payroll/components/*` | Move the dialog, its sections and types into `features/payroll` |
| FE-03 | Single-feature components in `shared/` | `PayrollFormDialog`, `PayrollDetailDialog`, `PayrollFilters`, `PayrollStats`, `ProviderDialog` | Move each one into its feature |
| FE-04 | The session context lives in a feature but is app infrastructure | `useAuth` from `features/auth` used by `MainLayout`, `SidebarContent`, `ProtectedRoute` | Move it to an app-level module |
| FE-05 | Features import each other's internals | `payroll ↔ providers`, `reports → dashboard`, `settings → providers` | A public `index.ts` per feature |
| FE-06 | No lint rule enforces boundaries | `eslint.config.js` | `no-restricted-imports` + `import/no-cycle`, after FE-02…05 |
| FE-07 | Inconsistent data access: hooks in `dashboard`, 4–7 inline queries in large pages | `Payrolls.tsx`, `CompanyConfig.tsx`, `MathTemplateManager.tsx` | A `hooks/` folder per feature |
| FE-08 | No code splitting: one 3,043 kB bundle | 0 `lazy(` in `src/` | `React.lazy` per route, `manualChunks` for charts |
| FE-09 | Thin safety net: 10.5 % statement coverage | `vitest.config.ts` thresholds | Characterization tests before FE-02/03/07 |
| FE-10 | Two landing pages | `src/shared/pages/LandingPage.tsx` and `payroll-landing-page/` | Keep one (product decision) |

Proposed order: **FE-A** (FE-09) → **FE-B** (FE-01) → **FE-C** (FE-02…05, 07)
→ **FE-D** (FE-06, 08, 10). Tests first, then the single source of truth, so
the payroll dialog is moved once.

Also pending for the next frontend pass: the 5 orphaned
`error.payroll_*_admin_only` keys in `en.json`/`ptbr.json`, and
`docs/design-system.md`, which is still in Portuguese (against ADR 0011).

## 4. Environment and infrastructure

- **C4: no password-reset e-mail is delivered.** `utils/redis_publisher.py`
  publishes `user.password_reset_requested` on the Redis pub/sub channel
  `payroll.events`; no consumer exists in this repository or in compose, and
  pub/sub drops messages when nobody is subscribed. See D6.
- **Rate limits are per process.** No `CACHES` setting exists, so DRF
  throttling uses Django's default `LocMemCache`: each gunicorn worker
  (`WEB_CONCURRENCY=3`) counts on its own, and a restart resets the counters.
  The 3/h and 5/h auth limits are really ×3. Point `CACHES` at the Redis that
  already runs.
- **Static files in production.** The `prod` image collects them, but Django
  does not serve them with `DEBUG=False`, and there is no production reverse
  proxy yet (ADR 0014).
