# 0015 — Class-based views only, reads through selectors, and a tested OpenAPI schema

- **Status:** Accepted
- **Date:** 2026-12-09
- **Tasks:** B1, B2 and B3 of the post-F6 architecture review (§8 of
  [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md))

## Context

The post-F6 review measured three related problems in the API layer:

1. **B1: reads that skipped the selectors.** There were 14 direct ORM accesses
   in `api/`: `Model.objects...` in 6 places and `get_object_or_404(Model, ...)`
   in 8. Some of them re-implemented tenant checks the selectors already apply.
2. **B2: `users/api/views.py` mixed three jobs.** The file declared 3
   serializers, 4 throttle classes and 7 `@api_view` functions. Function views
   cannot carry `throttle_scope`, so the file had its own
   `FunctionScopedRateThrottle` that duplicated DRF's `ScopedRateThrottle`.
3. **B3: an unusable schema.** `manage.py spectacular` reported 75 warnings and
   112 errors, and `check --deploy` reported 80 issues (78 from the schema).
   Swagger showed the action endpoints without request or response bodies.

## Decision

1. **Reads go through `application/queries/selectors.py`, including lookups
   by id.** New selectors: `provider_exists`, `payment_get_for_company`,
   `subscription_get_by_id`, `user_email_exists`. Generic detail views define
   `get_queryset()` with a selector instead of `queryset = Model.objects.all()`.
   Where the old code relied on `get_object_or_404`, the view raises Django's
   `Http404` when the selector returns `None`, so the 404 body is byte-identical.
   Catching `Model.DoesNotExist` in a view is still allowed, because it is an
   exception type, not a query.
2. **API views are class-based.** The 7 auth functions became `APIView`s that
   declare `throttle_scope` and use the project-wide `ScopedRateThrottle`, with
   the same scopes, rates and cache buckets. `FunctionScopedRateThrottle` and
   its 3 subclasses were deleted. Serializers live in `api/serializers.py`,
   never in `views.py`.
3. **The OpenAPI schema is a tested contract.** Every `APIView` that does not
   go through a serializer declares `@extend_schema(...)`, using the helpers in
   `core/openapi.py`, which are documentation only. `JWTCookieAuthentication`
   has an `OpenApiAuthenticationExtension` that publishes both the cookie and
   the Bearer transport. `SerializerMethodField` getters carry return type
   hints. `core/tests/test_openapi_schema.py` runs
   `spectacular --validate --fail-on-warn`, so any regression fails CI.

## Consequences

- **Measured:** schema warnings and errors went from 75/112 to **0/0**.
  `check --deploy` went from 80 issues to **2**: W004 (HSTS, opt-in by design)
  and W009, which only fires because of the dummy key in CI. The deprecated
  transition routes are now flagged `deprecated: true` in the schema.
- **Contract preserved:** 34 characterization tests
  (`users/tests/test_auth_views_contract.py`,
  `site_manage/tests/test_api_reads_through_selectors.py`) were written before
  the change, ran green against the old code, and still pass. They cover
  statuses, bodies, cookies, the 403/404 distinction, 405s and every throttle
  limit (3/hour, 5/hour shared between request and confirm, 10/hour).
- **Cost:** a new action view must ship its `@extend_schema`, or the suite fails.
  That cost is intended.

## Alternatives considered

- **Turning every action into a `GenericAPIView` with `serializer_class`:** this
  would also silence the warnings, but it bends validation that is
  deliberately manual today (for example, `change-password` returns a
  non-field error key that a serializer would turn into field errors).
  Rejected because it changes the error contract.
- **Keeping the function views with `@extend_schema`:** this would fix B3 but
  not B2. The custom throttle class would stay, along with two styles of view
  in one app.
