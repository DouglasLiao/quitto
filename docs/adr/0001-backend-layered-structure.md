# 0001 — Backend layered structure (DDD/CQRS per app)

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

The Django backend (`payroll-backend`) evolved from the traditional "fat models /
fat views" pattern into a layered layout inspired by Clean Architecture and DDD.
As the PJ payroll business rules grew, a clear convention was needed for where
each kind of code lives, so that different apps would not adopt divergent
layouts.

## Decision

Apps that hold meaningful business rules (`users`, `site_manage`) follow the
layered layout, from the edge inwards:

- **`api/`** — HTTP delivery: `views.py`, `serializers.py`, `urls.py`. Its only
  responsibility is to expose endpoints and bridge HTTP.
- **`application/`** — CQRS-style orchestration: `commands/` (writes: services
  that mutate state) and `queries/` (reads: `selectors.py`).
- **`domain/`** — pure business logic, with no ORM/framework dependency. It
  **exists only where there is real domain logic** (e.g.
  `site_manage/domain/payroll_calculator.py`). The `users` app has no `domain/`.
- **`infrastructure/`** — technical detail: ORM models (`models.py`),
  cross-cutting concerns (auth, pagination, permissions, signals), Redis and
  e-mail gateways.

Trivial apps, with no significant business rule, **stay flat** on purpose.
`app_emails` uses the standard Django layout (`models.py`, `services.py`,
`views.py`, `admin.py`) — adding layers to an almost empty app would be
over-engineering. `utils/` is a shared helper package, not a layered app.

## Consequences

- Predictable code location; a clear separation between delivery, application,
  domain and infrastructure.
- A deliberate, documented inconsistency: not every app is layered. The rule is
  "layers proportional to complexity", not "layers everywhere".
- The absence of `domain/` in an app is an intentional signal that it has no
  domain logic of its own, not an oversight.

## Alternatives considered

- **The standard Django layout in every app:** rejected for apps with business
  rules; it mixes HTTP, persistence and logic in the same file.
- **Uniform layers in every app (trivial ones included):** rejected as
  over-engineering for apps such as `app_emails`.
