# 0017 — Domain errors, tenant-scoped commands, and session hardening

- **Status:** Accepted
- **Date:** 2026-12-09
- **Tasks:** priorities 1–3 of the F8 architecture review (B-09 … B-11 in
  the refactoring plan (removed; see git history) §8.1)

## Context

A review after ADR 0016 found the following problems. The first three are
bugs, each confirmed by a test that failed on the old code.

1. **Bugs:**
   - **E1:** `PATCH /payrolls/<id>/` on a closed payroll answered **500**.
   - **E2:** `POST /users/subscriptions/<id>/renew/` with `end_date` answered
     **500**. This happened with a valid date too, not only a malformed one.
   - **E3:** a duplicate month answered a generic 400,
     `payroll_operation_failed`.
   - **Regression:** a `@transaction.atomic` introduced in ADR 0016 ended up on
     `delete_payroll` instead of `recalculate_payroll`. Its `select_for_update`
     then raised `TransactionManagementError` outside a transaction, so every
     PATCH failed in dev and production (`ATOMIC_REQUESTS` is off). The suite
     missed it because pytest-django wraps each test in a transaction.
2. **A1, `ValueError` as the domain error.** Twelve `raise ValueError(...)` in
   `PayrollService` were caught by views with `except ValueError`. A broken
   rule and a real bug looked the same, and any missing `except` meant a 500.
3. **A2/A3, commands trusted the caller.** `close_payroll(payroll_id)` and the
   other lifecycle commands did `Payroll.objects.get(pk=...)` with no tenant
   filter, so isolation depended on each view. `PayrollDetail` read the payroll
   without a lock, and the command then re-read it locked.
4. **A4–A7:**
   - read-only exporters lived in `commands/`;
   - the selector computed the dashboard trends;
   - `PayrollService` repeated the configuration lookup in three branches,
     computed the voucher value twice, and spread the lifecycle across
     `if status != ...` checks.
5. **A9:** the `users` API imported the internals of `site_manage`
   (serializers, selectors, pagination).
6. **S2/S3:**
   - the refresh-token cookie was never read, because the stock
     `TokenRefreshView` reads the request body;
   - there was no rotation and no revocation on logout;
   - logs carried e-mail addresses, usernames and CNPJs.

## Decision

1. **`core.errors.DomainError`.** Each rule violation is a subclass that
   declares a `kind` (validation / forbidden / not_found / conflict), a
   `message_key` and an optional `field`. The class has no Django or DRF
   imports, so `domain/` can use it.
   - `custom_exception_handler` maps it to HTTP, the same way for every view.
   - The free text goes to the log only, never to the client.
   - Views no longer translate errors with `try/except`. An AST guard forbids
     catching `ValueError`, `Exception` or `DomainError` in a view; registration
     is the only allowlisted case.
2. **One hierarchy per domain:**
   - `site_manage/domain/exceptions.py` defines `PayrollNotFound`,
     `ProviderNotFound`, `PayrollAlreadyExists` (409), `PayrollNotEditable`
     (409), `PayrollNotDeletable` (409), `PayrollTransition` (409),
     `InvalidPayrollInput` (400), `ProviderLimitReached`, `DefaultTemplate*`,
     `ReportUnavailable` (400) and `InvalidPeriodDate`.
   - `users/application/exceptions.py` defines `EmailAlreadyExists` (a field
     error), `InvalidToken`, `InvalidTimeout` (a field error), `InvalidPlan` and
     `CompanyUndeletable`.
   - `InvalidPayrollInputError` and `ReportUnavailableError` also subclass
     `ValueError`, so the pure calculator keeps its contract.
3. **`PayrollService(company=...)` is mandatory.**
   - Every lookup runs inside the company.
   - Writes lock the row they check, in the same transaction
     (`_lock_payroll`).
   - `delete_payroll` and `recalculate_payroll` receive an id. The views no
     longer pre-read the payroll or repeat the company comparison.
   - Creation maps the race on the unique key `(provider, reference_month)` to
     `PayrollAlreadyExistsError`.
   - `ProviderService.create_provider` locks the company row, so concurrent
     creations cannot exceed the plan.
4. **An explicit state machine.** `site_manage/domain/payroll_status.py` holds
   `TRANSITIONS`, `next_status`, `ensure_editable` and `ensure_deletable`. A
   test checks that its values match `PayrollStatus`.
5. **Structure:**
   - **A4:** the exporters (`csv`, `excel`, `report`, `email`, `_formatting`)
     move to `application/reports/`. The report reads through
     `payroll_list_for_month`.
   - **A5:** the dashboard arithmetic moves to `site_manage/domain/dashboard.py`.
   - **A6:** `_resolve_multipliers` and `_default_advance` replace the
     duplicated branches, the dead voucher calculation is removed, and the
     dead `payroll_filter` and `PaymentSerializer` are deleted.
   - **A9:** pagination moves to `core/pagination.py`. The `users` API imports
     only `site_manage.integration`, which gains `get_company_providers` and
     `ProviderRepresentation`. A test enforces this.
6. **Input through serializers:**
   - `SubscriptionRenewSerializer` handles renewal (E2);
   - `UpdateTimeoutSerializer` handles the timeout, so the view no longer
     parses `int()` itself.
7. **Session (S2):**
   - `CookieTokenRefreshView` reads the refresh token from the cookie, or from
     the body for API clients;
   - `ROTATE_REFRESH_TOKENS` and `BLACKLIST_AFTER_ROTATION` are on, with
     `token_blacklist` installed;
   - logout revokes the refresh token and needs no authentication, so an
     expired access token does not block it;
   - cookie lifetimes come from `SIMPLE_JWT` (`users/api/auth_cookies.py`);
   - no token travels in a response body.
8. **Privacy (S3):** logs use ids and `%`-style lazy formatting. Exception
   messages carry no e-mail or username either, because the handler logs them.
9. **Typing:** no `Any`. Untyped dicts get a `TypedDict` (for example
   `PayrollInput` / `InputValidation` in the calculator).

## Consequences

- **HTTP contract changes:**

  | Case | Before | Now |
  |---|---|---|
  | PATCH on a non-draft payroll | 500 | 409 `payroll_edit_only_draft` |
  | Renewal with `end_date` | 500 | 400 `invalid_date_format` (malformed) or 200 (valid) |
  | Duplicate month | 400 `payroll_operation_failed` | 409 `payroll_already_exists` |
  | Invalid transition (`transition/` and deprecated routes) | 400 `payroll_operation_failed` | 409 `payroll_invalid_transition` |
  | Refused report (malformed month, or a month not over) | 500 | 400 (same key) |
  | Switching to another tenant's provider | 500 | 404 |
  | Refresh response | tokens in the body | `{message}` plus cookies |

  The three new keys were added to `en.json` and `ptbr.json`. The frontend
  does not call refresh yet; it keeps redirecting to `/login` on a 401.
- **Validation:**
  - 21 tests were written first and ran red against the old code
    (`site_manage/tests/test_domain_errors_contract.py`,
    `users/tests/test_auth_session_and_privacy.py`). One of them uses
    `transaction=True` and reproduces the atomic regression.
  - 20 domain tests cover the state machine, the dashboard arithmetic and the
    error mapping.
  - Suite: **550 passed**, coverage **93%**.
- **Cost:** every caller of `PayrollService` must say which company it acts
  for, including the seeder and the tests. That cost is intended.
- **Database:** the `token_blacklist` migrations come from a third-party
  package and must run at deploy time.

## Alternatives considered

- **`PayrollService(actor=user)`:** this would bind the role as well, but role
  checks are the job of `permission_classes`. The tenant is the invariant the
  command has to protect. Rejected for now.
- **Mapping exceptions in each view:** this is what the code did before, and
  E1 shows how it fails. Rejected.
- **Keeping report refusals at 500:** that behaviour was frozen in T-08 to
  avoid changing the contract without approval. It is changed here, as part of
  the approved A1 item, because it is a client error.
