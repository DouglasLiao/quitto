# 0009 — Domain boundary between `users` and `site_manage`, and the direction of the dependency

- **Status:** Accepted
- **Date:** 2026-12-09
- **Tasks:** T-07, T-10 and T-11 of [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md)

## Context

Three symptoms of the same problem — the boundary between the two domain apps
was not respected:

1. **Views in the wrong app.** `PayrollMathTemplate` and `PayrollConfiguration`
   are `site_manage` models, but the views that manipulated them lived in
   `users/api/views.py` (~190 lines). The `users` app imported payroll
   serializers, selectors and models, and used **imports inside methods** to work
   around the coupling — which produced 4 `E402` and 6 `F811` lint findings.
   `PayrollConfigService`, which writes nothing but `site_manage` models, lived in
   `users/application/commands/user_service.py`.

2. **A disguised circular dependency.** `users/integration.py` did
   `from site_manage.integration import get_total_providers_for_super_admin`
   **inside the function**, a defensive late import to escape the cycle.
   `users/application/queries/selectors.py` imported from both `integration`
   modules. Since `site_manage.infrastructure.models` imports `users.models`, the
   direction was ambiguous both ways.

3. **A write during a read.** `selectors.math_template_list()` — a pure read by
   contract — called `PayrollMathTemplate.objects.create()` when it did not find
   the default template. Measured: a single `GET /users/math-templates/` inserted
   a row (0 → 1). The same `create` was duplicated in
   `payroll_service._calculate_payroll_values`. Besides violating the read/write
   split, two simultaneous requests against an empty database raced for the same
   unique `name`.

## Decision

### Whoever owns the model owns the code that manipulates it

The payroll configuration views and `PayrollConfigService` move to
`site_manage`:

- `site_manage/api/views.py` — the 5 views, with every import at the top;
- `site_manage/api/config_urls.py` — the routes;
- `site_manage/application/commands/payroll_config_service.py` — the service.

### The URLs do not change

`users/api/urls.py` does `path("", include("site_manage.api.config_urls"))`. The
paths are still `/users/math-templates/` and `/users/payroll-configs/`, with the
**same route names**. Changing the URL would break the frontend for no gain: the
problem was code ownership, not addressing.

### The dependency runs one way only: `site_manage` → `users`

The **domain and application** layers of `users` do not import `site_manage`
anywhere. Whatever they needed from the other app is now **injected**:

| Function | Before | Now |
|---|---|---|
| `users.integration.get_super_admin_stats_integration` | late import of `site_manage.integration` | takes `total_providers: int` |
| `users...selectors.subscription_can_add_provider` | called `get_provider_count_for_company` | takes `current_provider_count: int` |
| `users...selectors.super_admin_stats` | no parameters | takes `total_providers: int` |
| `users...user_service.SubscriptionService.can_add_provider` | `Provider.objects.filter(...)` | takes `current_provider_count: int` |

Composition happens in the **API layer**, the only place that legitimately knows
both domains, always through the public `integration` interface and always with a
top-level import:

- `users/api/views.py::SuperAdminStatsAPIView` fetches
  `site_manage.integration.get_total_providers_for_super_admin()` and injects it;
- `site_manage/api/views.py::ProviderListCreateAPIView` counts with its own
  selector `provider_count_for_company()` and injects that.

### Reading does not write

The existence of the default template becomes the responsibility of a data
migration (`0006_default_payroll_math_template`, idempotent) and of
`populate_db`. The selector and the service only **read**. With no template at
all, the calculation falls back to the domain's `DEFAULT_*_MULTIPLIER`
constants, which are numerically identical to the default template — the
calculation's result does not change.

## Consequences

- No observable API change: 42 contract tests written **before** the move passed
  unchanged **after** it.
- The defensive late imports are gone; lint went from 22 findings down to 7, and
  no `E402`, `F811` or `F821` is left. `users/api/views.py` shrank from 920 to
  about 735 lines.
- There are automated locks, based on the AST (not on a text search, which would
  false-positive on the very comments involved), making sure that no inner
  `users` module imports `site_manage` again and that no late import comes back.
- Injecting the count makes the signatures more verbose and shifts to the caller
  the duty of passing a correct number. In exchange, the functions become
  testable without a database and the direction of the dependency is explicit in
  the signature.
- `SubscriptionService.can_add_provider` still has no callers: it duplicates
  `subscription_can_add_provider`. It got the same injection so as not to keep
  the forbidden import, but removing it is task T-19 and **requires approval**.
- `site_manage` still imports `users` (`Company`, subscription selectors). That
  is the permitted direction and forms no cycle.

## Alternatives considered

- **Moving everything to `apps/<domain>/`**, as the refactoring prompt's
  template asked: rejected. There are 3 apps; moving them would break imports,
  the migrations' `app_label` and ADRs 0001–0007, with no benefit.
- **Changing the URLs to `/payroll-configs/`** (outside `/users/`): rejected. It
  breaks the frontend to fix a problem that is about code organization.
- **Keeping the late import and documenting it:** rejected. It is exactly the
  symptom that hides the cycle and that stops lint from being trustworthy.
- **Guaranteeing the default template with `get_or_create` in the selector:**
  rejected. It would still be a write on a read path, only without the race
  condition.

## Follow-up (T-19, 2026-12-09)

The role-based permission classes (`IsSuperAdmin`, `IsCustomerAdmin`,
`IsProvider`, `IsCustomerAdminOrReadOnly`) moved from
`site_manage/infrastructure/permissions.py` to
`users/infrastructure/permissions.py`, next to `UserRole`, which they depend on.
`users/api/views.py` used to get them through a re-export shim
(`users/api/permissions.py`), which hid a `users -> site_manage` import from
`test_the_users_api_composes_through_the_integration_interface`. Without the
shim, the `users` API imports its permissions from its own app, and
`site_manage` imports them from `users`, in the allowed direction.
