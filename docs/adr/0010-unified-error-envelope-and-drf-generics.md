# 0010 — Unified Error Envelope, Message Keys, and DRF Generics

- **Status:** Accepted; business-rule errors are raised as `DomainError` and mapped centrally since [0017](0017-domain-errors-tenant-scoped-commands-and-session-hardening.md)
- **Date:** 2026-12-09

## Context

1. Roughly 25 views returned ad-hoc error payloads (`{"error": "..."}`, `{"detail": "..."}`, or raw `serializer.errors`), forcing the frontend to guess shapes and hardcode backend strings.
2. Around 12 CRUD endpoints were written as verbose `APIView`s with hand-rolled pagination and validation instead of DRF generic views.

## Decision

1. **Single Error Envelope (`core/exceptions.py`):** Every API error is raised as a DRF `APIException` (or subclass such as `ValidationError`, `PermissionDenied`, `NotFound`, `ConflictError`) and formatted by `custom_exception_handler` into:
   ```json
   {
     "error": {
       "code": "validation_error",
       "message": "error.<key>",
       "field_errors": {}
     }
   }
   ```
2. **i18n Message Keys (`core/messages.py`):** Views and serializers emit stable keys (`error.*`, `success.*`) rather than hardcoded natural-language strings. The frontend translates them via `react-intl` (`ptbr.json` / `en.json`).
3. **DRF Generics for CRUDs:** Standard list/create/retrieve/update/destroy endpoints inherit from `generics.ListAPIView`, `generics.ListCreateAPIView`, and `generics.RetrieveUpdateDestroyAPIView`, delegating querysets to `application/queries/selectors.py`. Domain actions (`transition`, `calculate`, `bulk-vt-fare`, exports) remain explicit `APIView`s.

## Consequences

- **Positive:** One deterministic error contract across the entire API; elimination of ~200 lines of duplicated CRUD boilerplate; cleaner OpenAPI schema generation via `drf-spectacular`.
- **Negative:** Clients and tests must read `error.code`, `error.message`, and `error.field_errors` instead of top-level fields.

## Alternatives considered

- **Keep ad-hoc `Response(serializer.errors, 400)` in legacy views:** Rejected because it fragments frontend error handling (`apiError.ts`).
- **Convert domain actions into `ViewSet` `@action`s:** Rejected to preserve existing URL paths and explicit HTTP method boundaries.
