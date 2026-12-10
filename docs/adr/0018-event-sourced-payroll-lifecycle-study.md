# 0018 — Event-sourced payroll lifecycle (CQRS + ES study)

- **Status:** Accepted (study). Phases 1 and 2 implemented; phase 3 (optional NoSQL read model) not started
- **Date:** 2026-12-09
- **Scope:** the payroll status transitions only. Nothing else in the system
  changes its persistence model.

## Context

The backend separates `commands/` from `queries/`, but both sides share the
same models and database, and state is overwritten in place (see
"What this architecture is not" in [`ARCHITECTURE.md`](../../ARCHITECTURE.md)).
That is the right trade-off for the system as a whole. We still want a small,
real place to study CQRS and Event Sourcing, one that:

1. has a few well-defined state changes, which map naturally to events;
2. gains something from a history (today nobody can tell who closed or paid a
   payroll, or when it was reopened);
3. stays away from the money calculation and its open divergences
   ([`docs/BACKLOG.md`](../BACKLOG.md), N-1 to N-7);
4. can be removed without surgery.

The payroll lifecycle meets all four. It is already an explicit state machine
in `site_manage/domain/payroll_status.py`:

```
DRAFT --close--> CLOSED --mark_paid--> PAID
  ^                |
  +-----reopen-----+
```

Today `PayrollService._transition` locks the row, calls `next_status`,
overwrites `Payroll.status` / `closed_at` / `paid_at` and saves. The previous
state is lost.

## Decision

Build the lifecycle as an **event-sourced aggregate** in a new Django app,
`payroll_lifecycle`, with a separate write side (an event store) and read side
(projections).

### 1. Where it lives, and the dependency direction

A separate app, not a folder inside `site_manage`: the experiment stays
isolated, has its own migrations, and can be uninstalled.

```
core.urls (composition root)
   │  routes the transition URLs to payroll_lifecycle when the flag is on
   ▼
payroll_lifecycle ──────► site_manage.integration ──► site_manage
        (one way only; site_manage never imports payroll_lifecycle)
```

- `payroll_lifecycle` reads payrolls and writes the status projection **only
  through `site_manage.integration`** (`get_payroll_lifecycle_snapshot`,
  `apply_payroll_lifecycle_status`, `get_payroll_detail`), the same facade rule
  as ADR 0016. The only other `site_manage` modules it may import are the two
  pure ones that define the state machine, `site_manage.domain.payroll_status`
  and `site_manage.domain.exceptions`. Its API uses
  `users.infrastructure.permissions`, like every app.
- `core/tests/test_layer_boundaries.py` enforces this: the allowed imports, a
  pure `payroll_lifecycle/domain/` (no Django, DRF, application or
  infrastructure), and no import of `payroll_lifecycle` anywhere in
  `site_manage`.
- `site_manage` does not know the new app exists. The switch happens in
  `core/urls.py`, which already composes both apps: when
  `PAYROLL_LIFECYCLE_EVENT_SOURCED = True`, the routes `payrolls/<pk>/transition/`,
  `close/`, `mark-as-paid/` and `reopen/` are registered **before**
  `include("site_manage.api.urls")` and point at the new views. The URLs,
  request bodies and response shapes stay the same, so the frontend does not
  change.
- With the flag off, the system behaves exactly as today. With it on,
  `PayrollService._transition` raises `RuntimeError`, so nothing can change
  the status column behind the event stream's back.
- `core.urls.build_urlpatterns(event_sourced_lifecycle=...)` builds both
  variants; the tests mount the flag-on routes with
  `pytest.mark.urls("payroll_lifecycle.tests.urls_event_sourced")`.

### 2. File structure

```
payroll-backend/payroll_lifecycle/
├── __init__.py
├── apps.py
├── models.py                     # re-export shim (ADR 0002)
├── integration.py                # public facade: get_payroll_timeline()
│
├── domain/                       # pure Python: no Django, no ORM
│   ├── events.py                 # PayrollClosed, PayrollMarkedPaid, PayrollReopened,
│   │                             # LifecycleImported (frozen dataclasses + TypedDict payloads)
│   ├── commands.py               # ClosePayroll, MarkPayrollPaid, ReopenPayroll (frozen dataclasses)
│   ├── aggregate.py              # PayrollLifecycle: from_events(), decide(command) -> list[Event]
│   └── exceptions.py             # ConcurrencyConflictError (409); reuses PayrollTransitionError
│
├── application/
│   ├── commands/
│   │   └── handlers.py           # LifecycleCommandHandler(company_id=...) + command_for(action)
│   ├── projections/
│   │   ├── projector.py          # synchronous projection (status) + rebuild()
│   │   ├── async_projector.py    # process_batch()/drain(): outbox -> timeline
│   │   ├── status_projection.py  # updates Payroll.status/closed_at/paid_at via site_manage.integration
│   │   └── timeline_projection.py# one PayrollTimelineEntry per event; idempotent, order-independent
│   └── queries/
│       └── selectors.py          # timeline_for_payroll(), timeline_pending_count(), outbox_stats()
│
├── infrastructure/
│   ├── models.py                 # EventRecord (event store), OutboxMessage, PayrollTimelineEntry
│   ├── event_store.py            # load_stream, append(expected_version) + outbox rows, iter_streams
│   ├── outbox.py                 # claim_pending (SKIP LOCKED), mark_processed/failed, stats
│   └── serialization.py          # Event <-> (type, payload, schema_version)
│
├── api/
│   ├── views.py                  # PayrollLifecycleTransitionAPIView, PayrollTimelineAPIView
│   ├── serializers.py
│   └── urls.py                   # urlpatterns (timeline) + transition_urlpatterns
│
├── management/commands/
│   ├── rebuild_projections.py    # wipe the read models and replay every stream
│   └── run_projector.py          # the worker: loop | --once | --stats
│
├── migrations/
│   ├── 0001_initial.py
│   ├── 0002_event_store_append_only_trigger.py
│   └── 0003_outbox.py
└── tests/
    ├── conftest.py
    ├── urls_event_sourced.py     # the project routes with the flag on
    ├── test_aggregate.py         # given events → when command → then events / error
    ├── test_event_store.py       # append-only (model + trigger), version conflict, ordering
    ├── test_handlers.py          # tenant scope, bootstrap, rollback, a real two-thread race
    ├── test_projections.py       # projection = fold of the stream; rebuild is idempotent
    ├── test_outbox.py            # outbox atomicity, redelivery, order, poison, crash, SKIP LOCKED
    └── test_api_contract.py      # same responses as the site_manage transition routes
```

`INSTALLED_APPS` gains `"payroll_lifecycle"`. The existing guards
(`test_views_do_not_touch_models.py`, `test_import_hygiene.py`, the
integration-module scan) cover it by glob; `test_layer_boundaries.py` gains
the three lifecycle checks above. The flag is `PAYROLL_LIFECYCLE_EVENT_SOURCED`
(`core/settings/base.py`, `.env.example`), off by default.

### 3. Write side: the event store

One append-only table in PostgreSQL:

| Column | Type | Notes |
|---|---|---|
| `id` | bigserial | global order, used by projector checkpoints |
| `stream_id` | varchar | `payroll-<payroll_id>` |
| `version` | integer | 1, 2, 3… inside the stream |
| `event_type` | varchar | `PayrollClosed`, … |
| `schema_version` | smallint | for upcasting old payloads |
| `payload` | jsonb | the event data, no personal data |
| `company_id` | bigint, indexed | tenant scope on every read |
| `actor_id` | bigint, nullable | the user who issued the command |
| `occurred_at` | timestamptz | `timezone.now()` |

- **`UNIQUE (stream_id, version)` is the optimistic concurrency control.** A
  handler appends with `expected_version = len(stream)`. Two concurrent
  "close" requests both read version 1, and both try to write version 2; the
  second gets an `IntegrityError`, translated into
  `ConcurrencyConflictError` (409). No row lock is needed.
- **Append-only is enforced twice:** the model's `save()` refuses updates,
  `delete()` raises, and a migration adds a PostgreSQL trigger that rejects
  `UPDATE` and `DELETE` on the table.
- **Events are facts in the past tense** and carry only what the aggregate
  needs: `PayrollClosed {closed_at}`, `PayrollMarkedPaid {paid_at}`,
  `PayrollReopened {reason?}`.

### 4. The aggregate

`PayrollLifecycle` is rebuilt by folding the stream; it has no persistence
code.

```text
from_events(events)            -> PayrollLifecycle   # status, version, timestamps
decide(command) -> list[Event] # uses payroll_status.next_status; raises PayrollTransitionError
apply(event)    -> PayrollLifecycle                  # pure state transition, never fails
```

`decide` reuses `site_manage.domain.payroll_status.TRANSITIONS`, so there is
still one definition of which transitions are legal.

**Legacy payrolls.** Payrolls created before the feature have no stream. On
the first command, the handler appends a `LifecycleImported {status,
closed_at, paid_at}` event built from the current row, then the new event, in
one append with `expected_version = 0`. No data migration is needed, and the
bootstrap is visible in the timeline. It carries the actor of the command that
triggered it.

Every event's `occurred_at` is the command's `at`, stamped once by
`command_for`, so the event payload and its metadata never disagree.

### 5. Command flow

```
POST /payrolls/<pk>/transition/ {"action": "close"}
  │
  ▼  api view: parse input, no rules
LifecycleCommandHandler(company_id=request.user.company_id).handle(command_for(action, ...))
  │  transaction.atomic:
  │   1. site_manage.integration: the payroll exists and belongs to the company (else 404)
  │   2. event_store.load_stream("payroll-<pk>")   (bootstrap if empty)
  │   3. aggregate = PayrollLifecycle.from_events(stream)
  │   4. new_events = aggregate.decide(command)     (PayrollTransitionError → 409)
  │   5. event_store.append(stream, new_events, expected_version)  (conflict → 409)
  │        + one OutboxMessage per event             (same savepoint)
  │   6. projector.project(new_events): status only  (same transaction)
  ▼
response: the payroll, read through the existing site_manage selector

            ... later, in another process ...

run_projector (lifecycle-projector service)
  │  loop, one transaction per batch:
  │   1. outbox.claim_pending(N)          FOR UPDATE SKIP LOCKED
  │   2. for each message, in a savepoint:
  │        timeline_projection.project(event)   fold the stream up to its version
  │        ok   -> processed_at = now
  │        fail -> attempts += 1, last_error = exception class
  │   3. commit (releases the locks); sleep when idle
  ▼
GET /payrolls/<pk>/timeline/   (+ X-Timeline-Pending: events not projected yet)
```

The response is a **query after the command**: the handler returns nothing but
the new version, which keeps the command side honest.

### 6. Read side: projections

| Projection | Storage | Consistency | Why |
|---|---|---|---|
| **Status** | the existing `Payroll.status`, `closed_at`, `paid_at`, written by `PayrollService.apply_lifecycle_projection` | **always synchronous** (same transaction) | `ensure_editable`/`ensure_deletable` and every listing read this column. If it lagged, a payroll could be edited after it was closed |
| **Timeline** | new table `PayrollTimelineEntry` (payroll, event, actor, at) | **asynchronous** since phase 2 (outbox + `run_projector`) | Only for display, so eventual consistency is harmless here. The `X-Timeline-Pending` header makes the lag visible to the client |

`manage.py rebuild_projections` truncates the timeline, replays every stream
in global order and reapplies the status. Running it twice gives the same
result: that is the test that proves the read side is derived.

### 7. Phases

| Phase | What it teaches | Adds |
|---|---|---|
| **1. Synchronous** | Event store, aggregate, optimistic concurrency, projections, replay | Everything above, with projections in the write transaction |
| **2. Asynchronous** ✅ | Outbox, at-least-once delivery, idempotent and order-independent projections, poison messages, competing workers, lag | `OutboxMessage` written with the events; `run_projector` (compose service `lifecycle-projector`, profile `lifecycle`) projects the timeline; the status projection stays synchronous. Details in §9 |
| **3. Optional NoSQL read model** | Polyglot persistence, a read store shaped for one screen | The projector also writes a timeline document to MongoDB (below) |

### 8. Do we use a non-relational database?

**For the event store: no.** PostgreSQL already provides what an event store
needs:

- **Transactions:** the events and the outbox row (phase 2) commit together.
  This is what makes the outbox pattern work. With a separate store, it becomes
  a dual write.
- **`UNIQUE (stream_id, version)`:** optimistic concurrency for free.
- **`jsonb`:** flexible payloads, indexable if needed.
- **One more database is one more thing to run, back up and secure.**
  Dedicated event stores (EventStoreDB, Kafka as a log) earn their keep at a
  volume this system will not reach.

Redis, which already runs, is **not** a candidate for the event store: pub/sub
keeps nothing, and its persistence is not a database's durability. Redis
Streams could replace the outbox *relay* in phase 2, as a transport only.

**For a read model: optional, phase 3, only to study it.** A per-payroll
timeline is naturally a document:

```json
{
  "_id": "payroll-123",
  "company_id": 7,
  "status": "PAID",
  "version": 4,
  "entries": [
    {"event": "PayrollClosed", "at": "2026-12-01T10:00:00-03:00", "actor_id": 3},
    {"event": "PayrollReopened", "at": "2026-12-02T09:00:00-03:00", "actor_id": 3},
    {"event": "PayrollClosed", "at": "2026-12-02T11:00:00-03:00", "actor_id": 3},
    {"event": "PayrollMarkedPaid", "at": "2026-12-05T15:00:00-03:00", "actor_id": 5}
  ]
}
```

If phase 3 is done: MongoDB as a `mongo` compose service, written **only** by
the asynchronous projector (an upsert guarded by `version`, so replays are
idempotent), read **only** by `timeline_for_payroll`. It can be dropped and
rebuilt from PostgreSQL at any time, which is the point of the exercise: a read
store is disposable, and the event store is the truth. The tenant filter
(`company_id`) applies to every query, as it does in SQL.

For production use, a PostgreSQL table or materialized view would serve the
same screen with less operational cost. Phase 3 exists to learn, not because
the system needs it.

### 9. Phase 2 in detail: the outbox and the asynchronous projector

**Why per-message marking and not a checkpoint.** The first design had a
`ProjectionCheckpoint` ("projected up to global position N"). It was dropped:
`EventRecord.id` comes from a sequence, and concurrent transactions commit out
of id order. If id 41 commits after id 42, a projector that already moved its
checkpoint to 42 skips 41 forever, silently. Products that do use positions
work around it (wait for in-flight transactions, a commit-ordered log); marking
each outbox row is simpler and has no such hole.

**Guarantees, each pinned by a test (`test_outbox.py`):**

| Property | How | Test |
|---|---|---|
| No event without its message, and vice versa | the outbox row is inserted in the event's savepoint | refused command and lost race leave no message |
| At-least-once delivery | a message is marked only after it is projected, in the same transaction | a crash before commit projects and marks nothing; the next run does both |
| Redelivery is harmless | `PayrollTimelineEntry.event` is one-to-one; insert with `ignore_conflicts` | marking everything pending again changes no row |
| Order does not matter | `status_after` = fold of the stream **up to that version** | projecting in reverse gives the same timeline |
| A poison message is isolated | savepoint per message; `attempts`, `last_error` (class name only); parked after `MAX_ATTEMPTS = 5` | the other messages of the batch are projected; a parked one is no longer claimed |
| Workers never share a message | `SELECT … FOR UPDATE SKIP LOCKED` | a second connection claims nothing while the first holds the batch |

**Running it.** `docker compose --profile lifecycle up -d` starts
`lifecycle-projector`: the backend image, code and environment
(`extends: backend`, without ports or healthcheck), running
`python -u manage.py run_projector`. It stops cleanly on SIGTERM.
`run_projector --stats` prints `pending`, `parked` and `lag` (the age of the
oldest pending message); `--once` drains and exits.

**What it deliberately does not do (yet):** wake up on `LISTEN/NOTIFY` instead
of polling (1 s), expose metrics, or retry parked messages automatically (an
operator resets `attempts` after fixing the cause). Events written in phase 1,
before the outbox existed, have no message; their timeline was already
projected synchronously, and `rebuild_projections` covers any doubt.

## Consequences

**Gains**

- A complete, queryable history of every payroll transition, with the actor.
  This is the audit trail the system lacks.
- A safe place to learn the moving parts of CQRS and ES: streams, versions,
  replay, outbox, checkpoints, eventual consistency.
- No change to the API contract or the frontend; the flag turns it off.

**Costs**

- Two sources for the status while the flag exists: with the flag on, the
  events are the truth and the column is a projection. Only the new handler may
  change the status. A test fails if `PayrollService._transition` is called
  while the flag is on.
- Deleting a DRAFT payroll leaves its stream behind. The history outlives the
  row, on purpose; the timeline query hides streams whose payroll is gone.
- Events are forever. A payload change needs a new `schema_version` and an
  upcaster in `serialization.py`, never an edit of stored rows.
- More code than an audit table would need for the same history.

## Removal

1. Set `PAYROLL_LIFECYCLE_EVENT_SOURCED = False`: the original routes answer
   again.
2. Stop the worker (`docker compose --profile lifecycle down`), then
   `manage.py migrate payroll_lifecycle zero` (drops the tables and the
   trigger; proven reversible on the dev database).
3. Remove `"payroll_lifecycle"` from `INSTALLED_APPS`, the two lifecycle lines
   in `core/urls.py`, the flag, the lifecycle helpers in
   `site_manage/integration.py`, `payroll_get_for_company`,
   `PayrollService.apply_lifecycle_projection` and the guard in
   `_transition`, the `PAYROLL_CONCURRENT_UPDATE` key and the lifecycle checks
   in `test_layer_boundaries.py`, and the `lifecycle-projector` service in
   `docker-compose.yml`.
4. `Payroll.status` was kept up to date throughout, so no data needs to move.

## Validation

### Phase 1

- 56 tests in `payroll_lifecycle/tests/`, including a race between two real
  database connections (a barrier holds both after the read): exactly one
  wins, the other gets `ConcurrencyConflictError`, and the stream has no gap.
- Full suite: 654 passed. `check --fail-level WARNING`,
  `makemigrations --check` and `ruff` are clean. The OpenAPI schema validates
  with `--fail-on-warn` with the flag on and off.
- Dev database: 0001 + 0002 applied, reverted and reapplied; the trigger is
  present; `rebuild_projections` runs.

### Phase 2

- 69 tests in `payroll_lifecycle/tests/` (13 new, phase-1 tests adapted to the
  asynchronous timeline), including the `SKIP LOCKED` test on two real
  connections. Full suite: 657 passed; `check`, `makemigrations --check` and
  `ruff` are clean.
- Raw-SQL `UPDATE`/`DELETE` on the event store still hit the trigger; an ORM
  bulk delete is now also stopped earlier, by the outbox's `PROTECT`.
- Dev stack, end to end: two commands left 3 pending messages; the
  `lifecycle-projector` container drained them within seconds
  (`pending=0 parked=0 lag=0s`), the timeline matched the stream, and
  `docker stop` ended the worker cleanly (exit 0). 0003 was applied, reverted
  and reapplied; the dev event store was left empty, as found.

## Alternatives considered

- **An append-only audit table written by `PayrollService`.** The same
  history at a fraction of the cost, and the recommendation if the goal is
  only the audit. Rejected here because the goal is to study ES; this is the
  fallback if the study ends.
- **Event-source the whole payroll (values included).** Rejected: it mixes ES
  with the calculation engine and its open divergences, and it touches money.
- **A folder inside `site_manage`.** Rejected: harder to remove, and the new
  tables would mix with the core models.
- **EventStoreDB or Kafka as the store.** Rejected: an extra service, and the
  events could no longer commit atomically with the outbox and projections.
- **MongoDB as the event store.** Rejected: version uniqueness and
  multi-document transactions are possible but give up what PostgreSQL offers
  by default, and the outbox becomes a dual write.
