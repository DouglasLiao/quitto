# API

The interactive reference is generated from the code: `/api/docs/` (Swagger)
and `/api/redoc/` on the local stack. The schema is at `/api/schema/`. The
schema is tested: it must generate with **zero** drf-spectacular warnings
(`core/tests/test_openapi_schema.py`, ADR 0015), so every endpoint publishes its
request and response bodies and both auth transports. This page covers the
contracts that the schema does not express well.

## Authentication and roles

- JWT goes in an **httpOnly cookie** (`access_token` / `refresh_token`), issued
  by the login endpoint. `JWTCookieAuthentication` also accepts
  `Authorization: Bearer`.
- Roles (`users.models.UserRole`): `SUPER_ADMIN`, `CUSTOMER_ADMIN`, `PROVIDER`.
  The guard is each view's `permission_classes`
  (`users/infrastructure/permissions.py`). Tenant scoping happens in the
  selectors: a customer admin only sees their own company's data.
- The auth endpoints are throttled (`auth_login` 10/min, `auth_register`
  3/hour, `auth_password_reset` 5/hour, `auth_change_password` 10/hour).

## Error envelope (ADR 0010)

Every error, whether 400, 401, 403, 404, 405, 409, 429 or 500, has the same
shape:

```json
{"error": {"code": "validation_error", "message": "error.<key>", "field_errors": {"field": ["error.<key>"]}}}
```

`message` and `field_errors` carry **keys** from `core/messages.py`, which the
frontend translates (`payroll-frontend/src/i18n/{en,ptbr}.json`). A new key
must be added to all three files. A 500 never carries exception text.

Range validation on money and percentages (ADR 0013):
`error.validation_negative_value` and `error.validation_percentage_out_of_range`.

## Pagination

List endpoints return `{count, next, previous, results}`
(`CustomPageNumberPagination`). Known exceptions that still return a plain
array: `GET /users/companies/<pk>/admins/` and `/providers/`. Changing them
breaks clients, so it awaits decision no. 6 in the plan.

## Deprecated, still served

| Route | Replacement | Note |
|---|---|---|
| `POST /payrolls/<pk>/close/`, `/mark-as-paid/`, `/reopen/` | `POST /payrolls/<pk>/transition/` with `{"action": "close" \| "mark-paid" \| "reopen"}` | No removal date yet (decision no. 5) |
| `absence_hours` and `vt_discount` fields | `absence_days` / automatic voucher | Still read by the calculator (decision no. 4) |

## Not part of the contract

`GET /health/` exists for container healthchecks (ADR 0014). Do not build
features on it.
