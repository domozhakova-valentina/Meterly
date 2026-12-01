# Meterly — Architecture

**Owner:** Valentina Domozhakova<br>
**Version:** CP2 review · 2026-12-01<br>
**Status:** CP2 API implemented and checked locally; hosted CI and submission pending.

## 1. Overview

Meterly provides a workspace-scoped REST API for recording customer usage, explaining monthly totals and checking quotas. The SaaS operator configures customers, meters and limits; the integrating application submits events and uses quota snapshots to make its own decisions. Meterly does not enforce access to the host application or perform billing.

The MVP is a **modular monolith**: one Python 3.12 / FastAPI application and one PostgreSQL database. Pydantic validates requests, SQLAlchemy manages persistence, and Alembic manages migrations. Synchronous database access and synchronous request handlers are sufficient for the initial load target. There are no workers, brokers, external billing providers or mandatory UI.

## 2. System context

![D-01 — System context](diagrams/D-01-context.svg)

[Editable diagram](diagrams/D-01-context.drawio)

The operator configures the metering context and reviews usage; the SaaS application records events and checks limits. Both use the same workspace-scoped API. The application, not Meterly, decides whether to permit an operation.

## 3. Container architecture

![D-02 — Containers and modules](diagrams/D-02-containers.svg)

[Editable diagram](diagrams/D-02-containers.drawio)

| ID | Component | Responsibility | Requirements |
|---|---|---|---|
| C-01 | API and authentication | Validate API key, derive workspace, validate inputs, map errors, assign request ID | All US; NFR-001, 003, 005, 007 |
| C-02 | Registry | Seeded customers/meters at CP2; public API at CP3 | US-001 |
| C-03 | Metering | Accept unique events, handle replays/conflicts, calculate usage and event breakdown | US-002–004; NFR-002 |
| C-04 | Quotas (CP3) | Planned limit configuration and status API | US-005–006 |
| C-05 | Persistence | Workspace-scoped queries, transactions, constraints and migrations | NFR-002, 003, 004 |
| C-06 | PostgreSQL | Durable source of truth for events and configuration | NFR-001, 002, 003, 004, 009 |
| C-07 | Delivery workflow | Fixed dependencies, container build, CI and reproducible startup | NFR-006, 008, 009 |

Dependencies flow from API → application services → persistence → PostgreSQL. Quotas may reuse the usage calculation, not the HTTP handler. Keep business rules in services rather than duplicating them in endpoints. Each write owns a short transaction; acknowledge success only after commit. No application in-memory counters or distributed locks are required.

## 4. Database design

![D-04 — Entity relationship diagram](diagrams/D-04-erd.svg)

[Editable diagram](diagrams/D-04-erd.drawio)

### Entities and constraints

Use internal UUID only for the workspace. All other IDs are client-provided local strings (1–128 characters, letters/digits/dot/underscore/hyphen, beginning with a letter or digit). Local IDs are case-sensitive. Every domain table carries `workspace_id`. `quantity` and `limit_value` are BIGINT; timestamps use TIMESTAMPTZ. These are design decisions to make validation and database constraints consistent.

| Table | Columns (all NOT NULL) | Primary key and foreign keys | Other constraints |
|---|---|---|---|
| `workspaces` | `id UUID`, `name TEXT`, `api_key_hash CHAR(64)` | PK `id` | UNIQUE `api_key_hash`; digest of a high-entropy key |
| `customers` | `workspace_id UUID`, `customer_id VARCHAR(128)` | PK `(workspace_id, customer_id)`; FK workspace | Local ID format |
| `meters` | `workspace_id UUID`, `meter_code VARCHAR(128)`, `unit VARCHAR(64)` | PK `(workspace_id, meter_code)`; FK workspace | Local code and unit format; no update endpoint in MVP |
| `usage_events` | `workspace_id UUID`, `event_id VARCHAR(128)`, `customer_id VARCHAR(128)`, `meter_code VARCHAR(128)`, `quantity BIGINT`, `occurred_at TIMESTAMPTZ`, `accepted_at TIMESTAMPTZ` | PK `(workspace_id, event_id)`; composite FKs to customer and meter | CHECK `quantity BETWEEN 1 AND 1000000000`; immutable after insert |
| `quotas` | `workspace_id UUID`, `customer_id VARCHAR(128)`, `meter_code VARCHAR(128)`, `limit_value BIGINT`, `updated_at TIMESTAMPTZ` | PK `(workspace_id, customer_id, meter_code)`; composite FKs to customer and meter | CHECK `limit_value BETWEEN 0 AND 9007199254740991` |

Composite FKs `(workspace_id, customer_id)` and `(workspace_id, meter_code)` ensure that both referenced entities belong to the event or quota's workspace. Use restrictive deletion behavior; deletion is outside MVP. Set `accepted_at` and `updated_at` server-side. Store UTC instants; normalize request timestamps to UTC with microsecond precision. Meter `unit` uses the same identifier pattern with max length 64.

### Idempotency and concurrency

The database primary key `(workspace_id, event_id)` is the final authority for uniqueness. An application-side existence check by itself cannot protect against concurrent requests.

1. Authenticate and validate request shape; normalize the timestamp and compare canonical fields `(customer_id, meter_code, quantity, occurred_at)` for any existing ID in this workspace.
2. If found and equal, return `200 already_accepted`; if different, return `409 event_id_conflict`. This also applies to an already accepted event retried after a UTC month change. A new event from a previous month is rejected.
3. For new IDs, capture server UTC time once, validate the period and entities, and attempt `INSERT ... ON CONFLICT (workspace_id, event_id) DO NOTHING RETURNING ...` in a short READ COMMITTED transaction.
4. If inserted, commit and return `201 accepted`. If no row was inserted, perform a separate SELECT in the same transaction (new statement snapshot under READ COMMITTED) and compare the winning row; return replay or conflict. Do not use an upsert that overwrites the event.
5. If the database is unavailable or commit outcome is uncertain, return a retryable 503; the caller retries using the same ID and payload. Never report success before commit.

Capture the UTC month at the beginning of the business operation. Accept a new event only if it is in that month and no more than 60 seconds ahead of the server time; even the skew allowance cannot cross a UTC month boundary. This is the CP2 clarification of R-05. Use an injectable clock in boundary tests.

### Queries and indexes

Primary keys support exact scoped lookups. Add one reporting index:

```sql
CREATE INDEX ix_usage_events_reporting
    ON usage_events (workspace_id, customer_id, meter_code, occurred_at, event_id);
```

The implemented usage query selects events once for the authenticated workspace, customer,
meter and half-open UTC month interval `[start, end)`, ordered by `occurred_at, event_id`.
The service builds the complete breakdown and sums integer quantities from those same rows,
so total and detail describe one statement snapshot. There is no separate counter or pagination.
The implementation is in `repositories/metering.py` and `services/metering.py`.

For CP3, quota configuration will upsert one active policy on its composite key. The quota
status query must read the policy and current usage consistently. PostgreSQL SUM(BIGINT)
returns NUMERIC; convert it to an exact integer, never a float.

### Storage lifecycle

- Apply schema through Alembic migrations. The step-1 implementation is `migrations/versions/0001_initial.py`; an UPDATE/DELETE trigger protects accepted events. This document describes the target design, not migration execution evidence.
- Provision two workspaces with overlapping local identifiers and different API keys for isolation tests. Store only key digests in PostgreSQL; generate local test keys at setup time.
- Seed events using the current test clock; month-boundary fixtures can be inserted directly as previously accepted historical events for read tests.
- Retain accepted events for the entire coursework dataset. No retention job or event edit/delete API is included. Review storage growth and full-breakdown response size after load testing; pagination/retention would need a contract change.
- Persist database data in a named volume. See [Deployment and quality targets](#6-deployment-and-quality-targets) for backup and restore targets.

**Verification:** implemented CP2 cases and planned CP3/NFR work are distinguished in the [traceability matrix](../requirements/traceability.md).

## 5. Key workflows

### Event ingestion and safe retry

![D-05 — Event ingestion and safe retry](diagrams/D-05-ingest.svg)

[Editable diagram](diagrams/D-05-ingest.drawio)

The service checks an existing event ID before rejecting a new event for its timestamp. A committed event can therefore be replayed after month end. The transaction and concurrency behavior are defined in [Database design](#4-database-design).

### Conflicting event ID

![D-06 — Conflicting event ID](diagrams/D-06-conflict.svg)

[Editable diagram](diagrams/D-06-conflict.drawio)

A changed canonical payload produces `409 event_id_conflict`. The original event and usage total remain unchanged. If the database is unavailable or the commit outcome is uncertain, return 503 and let the caller retry using the same ID and payload.

### Usage and quota reads

**Usage (US-004).** Select accepted events for one workspace/customer/meter and UTC calendar month. Return the sum and matching breakdown from one consistent database snapshot (one query or a read-only repeatable-read transaction). An empty matching set returns zero. Historical months can be read, but new historical events cannot be inserted. The initial contract returns the full breakdown without pagination; this is appropriate for the bounded teaching dataset, not a claim of unlimited capacity.

**Quota (US-005/006).** Store one active non-negative integer limit per workspace/customer/meter. An update takes effect for the current month immediately. Read the limit and current-month sum in one SQL statement or consistent snapshot. `remaining = max(0, limit - used)` and `reached = used >= limit`. No quota returns `not_configured` and null limit/remaining/reached. This read cannot reserve capacity or prevent concurrent consumption.

## 6. Deployment and quality targets

![D-03 — Test deployment](diagrams/D-03-deployment.svg)

[Editable diagram](diagrams/D-03-deployment.drawio)

Docker Compose runs `api` (port 8000, bound to 127.0.0.1) and `db` (internal TCP 5432) on a private network; PostgreSQL uses a named volume. Secrets are supplied via local ignored `.env`/CI secret injection; `.env.example` contains placeholders only. Run migrations before API readiness and provision demo data with a separate command. `/health` tests process liveness; `/ready` checks database connectivity and migration compatibility. Database health uses `pg_isready`.

Use the CP1 NFR benchmark: 2 vCPU / 4 GiB combined API+DB host, 100 workspaces × 10 customers × 2 meters, 100,000 events, 2 min warm-up, 10 min at 10 req/s. Proposed mix: 50% ingestion, 30% usage, 20% quota; distribute initial events uniformly (50 per combination). Record actual test environment and cache conditions. Targets remain p95 ≤ 500 ms ingestion, ≤ 300 ms reads, < 1% HTTP 5xx, no OOM. These are test targets, not measured results.

Proposed recovery target: daily logical backups to storage outside the database volume, RPO ≤ 24 h (assuming a successful daily backup), test restore ≤ 10 min and no missing records from the captured snapshot. Verify backup freshness and restore a 1,000-event fixture; host/volume loss is not zero-loss. Agree this target with the supervisor before CP2 acceptance. No automatic failover or production SLA is promised.

C-07 is defined in `.github/workflows/ci.yml`: Ruff, Mypy, PostgreSQL tests, coverage, package/image builds, isolated Compose verification and Gitleaks. Local results and coverage are in [test strategy](../quality/test-strategy.md); hosted execution is still pending. The [CD plan](../../deploy/cd-plan.md) describes the CP3 test environment, immutable images, migrations, smoke and rollback.

## 7. Security and failure handling

- The caller supplies `X-API-Key`; workspace identity comes from the authenticated key, never the body, query or arbitrary workspace header. Use high-entropy keys provisioned outside the public API; store their SHA-256 digests, never raw keys. Rotate by replacing the digest and distributing the new key securely; the old key stops working. MVP has one key per workspace, no separate operator role.
- All lookups and writes are scoped to the authenticated workspace. Composite foreign keys prevent cross-workspace relationships; application authorization checks are still required. IDs are local to a workspace: an ID existing only elsewhere returns the same 404 as an unknown ID; overlapping IDs resolve only to the caller's own entities.
- Invalid credentials return 401, missing entities 404, conflicts 409, malformed inputs 422. Unavailable database or uncertain commit returns 503; never acknowledge an unconfirmed write. Retrying the same event ID resolves an uncertain outcome without double counting. Unexpected errors return a generic 500.
- Log request ID, operation, status and duration; do not log raw API keys, request bodies, customer IDs or event payloads. Expose only minimal health/readiness information. Bind the teaching API to localhost; DB has no published host port. Any public exposure requires TLS termination before accepting credentials.

## 8. Implementation scope and decisions

Implement workspace authentication, seeded customer/meter, `POST /v1/events` (new/replay/conflict), `GET /v1/usage` including breakdown, and `/health`, `/ready`. This demonstrates a real request → business rule → PostgreSQL → response path. Customer/meter registration and quota endpoints are fully specified now but may be implemented at CP3. See the [contract](../../api/openapi.yaml) and [API examples](../api/api.md).

- [ADR-001 — Modular monolith](../adr/ADR-001-modular-monolith.md)
- [ADR-002 — PostgreSQL and event ledger](../adr/ADR-002-postgresql.md)
- [ADR-003 — Synchronous REST](../adr/ADR-003-rest.md)
- [Traceability matrix](../requirements/traceability.md)

### CP2 requirement clarifications

The design retains BR-001–004, US-001–006 and NFR-001–009. New event time and replay semantics are defined in section 4; quota semantics in section 5. Input limits, identifier formats and response details are in [API contract](../api/api.md). The 60-second skew, proposed benchmark mix and 24-hour recovery point objective require confirmation before submission. The CP1 documents must reflect these decisions. Full breakdowns are intentionally unpaginated for the teaching dataset; no per-tenant rate-limit or production SLA is promised.

The diagrams describe the target implementation. Confirm them against actual code, Compose and test evidence before tagging `cp2`. Each SVG has a matching editable diagrams.net source; update the export when editing its source.

### Repository reconciliation and open decisions

The CP1 snapshot is preserved at `cp1`; its SHA is recorded in README. CP2 uses seeded setup,
while public registry and quota APIs remain CP3. R-05/AC-007 define the proposed 60-second time
allowance; AC-003/006/013 distinguish foreign-only IDs from overlapping workspace-local IDs.
No BR/US/AC/NFR identifiers were removed.

| Decision | Current design | Confirmation / evidence |
|---|---|---|
| Clock skew | At most 60 seconds ahead, never outside captured UTC month | Pending supervisor confirmation; no approval evidence supplied |
| Benchmark | 50% ingestion / 30% usage / 20% quota, dataset/resources in section 6 | Pending supervisor confirmation; full mix requires CP3 |
| Recovery | RPO <=24 h with successful daily external backup; restore <=10 min | Pending supervisor confirmation; no recovery measurement claimed |
| AI/ML applicability | Not applicable: deterministic integer ledger, exact sums and quota arithmetic; no inference/model dependency | Technical rationale reviewed; supervisor acceptance of N/A not supplied |

The local business slice, test strategy, coverage baseline, CI definition and CD plan are present.
Before tagging CP2, complete hosted CI (including a failing-check demonstration), a clean-checkout
container run and the confirmations above. PR #1 was closed at the owner's request; agree the
individual review procedure with the supervisor. Local self-review is not a recorded exception
to the coursework's PR/self-review requirement.
