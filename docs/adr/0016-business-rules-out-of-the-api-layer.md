# 0016 — Business rules leave the API layer; integration modules are facades

- **Status:** Accepted; views no longer map domain exceptions themselves since [0017](0017-domain-errors-tenant-scoped-commands-and-session-hardening.md)
- **Date:** 2026-12-09
- **Tasks:** F7 follow-up to [0015](0015-class-based-views-and-tested-openapi-schema.md)

## Context

ADR 0015 removed `Model.objects` from `api/`. A second sweep of the API layer
found rules and writes that were still there in other forms:

1. **Business rules in views:**
   - the plan limit when creating a provider;
   - the bulk VT fare `UPDATE` inside a `transaction.atomic()`;
   - "only a DRAFT payroll can be deleted";
   - "the default math template is immutable";
   - "company 1 cannot be deleted";
   - the approve/reject and notify sequence;
   - encrypting and publishing the password-reset token;
   - turning the dashboard period into a list of months.
2. **Queries in views:** `get_queryset()` refined selector querysets with
   `.filter(...)` (provider and payroll filters, the company drill-down), and
   `PayrollDetail.update` called `refresh_from_db()`.
3. **Queries in serializers:** `CompanySerializer` fell back to
   `obj.users.filter(...).count()` and to `obj.providers.count()`.
   `SubscriptionSerializer` derived the status itself.
4. **An ADR 0009 violation:**
   - `users/application/commands/company_manager.py` imported
     `site_manage.integration` to create the default payroll configuration;
   - no guard covered `application/commands`.
5. **Integration modules with their own ORM code:**
   - `users/integration.py` held the Super Admin statistics queries, which the
     `users` selector then imported;
   - `site_manage/integration.py` ran `get_or_create` and `count()` directly.

## Decision

1. **Views are thin adapters.** A view may only:
   - parse the request and validate input (a serializer);
   - call a selector or a command;
   - map domain exceptions to HTTP errors;
   - serialize the response.

   It never refines a queryset, writes, deletes or opens a transaction.

2. **Every rule lives in a command or in `domain/`.** Commands raise domain
   exceptions, and the view maps each one to the existing error key:

   | Command | Exception → HTTP |
   |---|---|
   | `ProviderService.create_provider` | `ProviderLimitReachedError` → 400 |
   | `ProviderService.bulk_update_vt_fare` | — |
   | `PayrollService.delete_payroll` | `PayrollNotDeletableError` → 409 |
   | `PayrollConfigService.update_template` / `delete_template` | `DefaultTemplateImmutableError` → 403 |
   | `PayrollConfigService.ensure_default_config` | — |
   | `CompanyManager.delete_company` | `CompanyUndeletableError` → 403 |
   | `CompanyManager.register_and_notify` / `approve_and_notify` / `reject_and_notify` | — |
   | `UserService.send_password_reset` | — |

   `ConflictError` (409) moved to `core/exceptions.py`.

3. **Pure rules go to `domain/`:**
   - `site_manage/domain/periods.py` covers period resolution and the month list;
   - `users/domain/subscription.py` holds the status label (`Inativa` /
     `Expirada` / `Ativa`; the literals stay, see B-07).

4. **Filters are selectors.** New selectors:
   - `provider_list_filtered`
   - `payroll_list_filtered`
   - `provider_list_for_company`
   - `provider_count_total`
   - `user_get_by_login`, which replaces
     `UserService.get_user_by_email_or_username`, a read that sat in a command.

   The Super Admin statistics queries moved into `super_admin_stats`.

5. **Serializers never query.** `CompanySerializer` reads the annotations of
   `company_list_filtered()` and has no fallback.

6. **ADR 0009 by injection.** `CompanyManager.register_company` and
   `approve_company` take a required keyword argument,
   `provision_payroll_config`, typed by a `PayrollConfigProvisioner` protocol.
   The users API views pass `site_manage.integration.create_default_payroll_config`.

7. **`integration.py` modules are facades:** each function delegates to a
   selector or a command.

8. **Guards in the suite:**
   - `core/tests/test_views_do_not_touch_models.py` also forbids `.filter(`,
     `.exclude(`, `.update(`, `.delete()`, `refresh_from_db`,
     `transaction.atomic` and `from django.db` in `*/api/views.py`;
   - `core/tests/test_layer_boundaries.py` (AST) checks that serializers never
     query, that the users inner layers (everything except `api/`, `tests/` and
     `migrations/`) never import `site_manage`, and that `integration.py` neither
     imports models nor touches `.objects`.

## Consequences

- **The contract is preserved.** 40 characterization tests were written before
  the change:
  - `site_manage/tests/test_business_rules_out_of_views.py`;
  - `users/tests/test_business_rules_out_of_views.py`.

  They cover statuses, error keys, bodies, cross-tenant isolation, the
  notify-before-delete order on reject, and the status labels. All of them ran
  green against the old code and still pass, together with the password-reset
  tests.
- **Patch targets in tests:** the reset publisher is patched at
  `utils.redis_publisher.event_publisher...`, the object itself, instead of
  through the module that happens to import it.
- **Measured:** 504 tests and 91% coverage. There is no `.filter`, write or
  transaction in `api/`, and no `site_manage` import in the users inner layers.
- **Accepted remainder:** generic views still persist plain CRUD with no rule
  through the `ModelSerializer`, via the default `perform_create`,
  `perform_update` and `perform_destroy`. That is DRF's adapter for a row with
  no behaviour. As soon as a rule appears, it moves to a command, as
  `ProviderListCreate`, `PayrollDetail`, `PayrollMathTemplateDetail` and
  `CompanyDetail` now do.
- **Accepted remainder:** `company_list_filtered` counts providers through the
  ORM reverse relation `providers`. It is a join with no import, kept for the
  single-query listing (ADR 0012).

## Alternatives considered

- **A `site_manage` signal on `Company` creation** to provision the
  configuration: this would remove the injected argument, but it hides a
  required step of registration behind an implicit hook, and the project
  already removed an orphaned signal for that reason (ADR 0005). Rejected.
- **Keeping the rules in `perform_*` and testing them there:** cheaper, but the
  rules cannot be reused (management commands, integration) and the views stay
  fat. Rejected.
