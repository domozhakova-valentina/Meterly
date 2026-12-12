# Meterly — Architecture

**Owner:** Valentina Domozhakova<br>
**Version:** CP3 · 2026-12-13<br>
**Status:** MVP verified in CI and on the test stack.

## 1. Overview

Meterly provides a workspace-scoped REST API for recording customer usage, explaining monthly totals and checking quotas. The SaaS operator configures customers, meters and limits; the integrating application submits events and uses quota snapshots to make its own decisions. Meterly does not enforce access to the host application or perform billing.

The MVP is a modular monolith with one FastAPI application and one PostgreSQL database. Pydantic validates requests, SQLAlchemy runs database queries and Alembic manages schema changes. Requests run synchronously. The load test will show how this setup performs against the target.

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
| C-02 | Registry | Create and read customers and meters in the caller's workspace | US-001 |
| C-03 | Metering | Accept unique events, handle replays/conflicts, calculate usage and event breakdown | US-002–004; NFR-002 |
| C-04 | Quotas | Store one active limit and report its status for the current UTC month | US-005–006 |
| C-05 | Persistence | Workspace-scoped queries, transactions, constraints and migrations | NFR-002, 003, 004 |
| C-06 | PostgreSQL | Durable source of truth for events and configuration | NFR-001, 002, 003, 004, 009 |
| C-07 | Delivery workflow | Build and check the image, publish it to GHCR and deploy it to `meterly-test` | NFR-006, 008, 009 |

Requests flow from the API through the service and repository layers to PostgreSQL. Quotas share the event filters used for usage. Business rules live in services. A write reports success after its transaction commits.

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

Primary keys support lookups within a workspace. The reporting index is:

```sql
CREATE INDEX ix_usage_events_reporting
    ON usage_events (workspace_id, customer_id, meter_code, occurred_at, event_id);
```

The implemented usage query selects events once for the authenticated workspace, customer,
meter and half-open UTC month interval `[start, end)`, ordered by `occurred_at, event_id`.
The service builds the complete breakdown and sums integer quantities from those same rows,
so total and detail describe one statement snapshot. There is no separate counter or pagination.
See the [metering repository](../../src/meterly/repositories/metering.py) and [service](../../src/meterly/services/metering.py).

Setting a quota inserts or updates one row for the workspace, customer and meter. The [quota query](../../src/meterly/repositories/quotas.py) reads the limit and the usage sum in one SQL statement and converts the total to an exact integer.

### Storage lifecycle

- Alembic applies the [initial migration](../../migrations/versions/0001_initial.py). A database trigger protects accepted events from updates and deletes.
- Provision two workspaces with overlapping local identifiers and different API keys for isolation tests. Store only key digests in PostgreSQL; generate local test keys at setup time.
- The demo seed creates accounts and registry records. The smoke script sends fresh events. Automated tests insert historical fixtures when checking month boundaries.
- Retain accepted events for the entire coursework dataset. No retention job or event edit/delete API is included. Review storage growth and full-breakdown response size after load testing; pagination/retention would need a contract change.
- Persist database data in a named volume. See [Deployment and quality targets](#6-deployment-and-quality-targets) for backup and restore targets.

The [traceability matrix](../requirements/traceability.md) links these rules to the relevant tests.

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

**Usage (US-004).** The query reads the accepted events for a workspace, customer, meter and UTC calendar month. The service sums those same rows and returns the whole breakdown. An empty period returns zero. Clients can query historical months. New events must use the current UTC month.

**Quota (US-005/006).** A limit update takes effect immediately. The service returns `remaining = max(0, limit - used)` and `reached = used >= limit`. With no quota, the status is `not_configured` and the limit, remaining and reached fields are `null`. The SaaS application decides how to use the status.

## 6. Deployment and quality targets

![D-03 — Test deployment](diagrams/D-03-deployment.svg)

[Editable diagram](diagrams/D-03-deployment.drawio)

Docker Compose publishes the API on `127.0.0.1:8000`. PostgreSQL listens inside the Compose network and uses a named volume. The test stack reads `.env` and the demo keys from the runner's local files. The workflow runs migrations before starting the API. `/health` checks the API process. `/ready` checks database access and the Alembic revision.

The [CI checks](../../.github/workflows/quality.yml) publish the verified image to GHCR. The [deployment workflow and instructions](../../deploy/cd-plan.md) explain how the Windows runner pulls by digest and runs the full smoke test. The load and recovery targets are in the [NFR register](../requirements/nfr.md), with current results in the [quality report](../quality/report.md).

## 7. Security and failure handling

- The caller supplies `X-API-Key`; workspace identity comes from the authenticated key, never the body, query or arbitrary workspace header. Use high-entropy keys provisioned outside the public API; store their SHA-256 digests, never raw keys. Rotate by replacing the digest and distributing the new key securely; the old key stops working. MVP has one key per workspace, no separate operator role.
- All lookups and writes are scoped to the authenticated workspace. Composite foreign keys prevent cross-workspace relationships; application authorization checks are still required. IDs are local to a workspace: an ID existing only elsewhere returns the same 404 as an unknown ID; overlapping IDs resolve only to the caller's own entities.
- Invalid credentials return 401, missing entities 404, conflicts 409, malformed inputs 422. Unavailable database or uncertain commit returns 503; never acknowledge an unconfirmed write. Retrying the same event ID resolves an uncertain outcome without double counting. Unexpected errors return a generic 500.
- Log request ID, operation, status and duration; do not log raw API keys, request bodies, customer IDs or event payloads. Expose only minimal health/readiness information. Bind the teaching API to localhost; DB has no published host port. Any public exposure requires TLS termination before accepting credentials.

## 8. Implementation scope and decisions

The CP3 API covers all six MVP stories, including registration, event accounting and monthly quotas. See the [contract](../../api/openapi.yaml) and [API examples](../api/api.md).

- [ADR-001 — Modular monolith](../adr/ADR-001-modular-monolith.md)
- [ADR-002 — PostgreSQL and event ledger](../adr/ADR-002-postgresql.md)
- [ADR-003 — Synchronous REST](../adr/ADR-003-rest.md)
- [Traceability matrix](../requirements/traceability.md)

### Open decisions

| Decision | Current design | Confirmation / evidence |
|---|---|---|
| Clock skew | At most 60 seconds ahead within the current UTC month | Implemented and tested. Supervisor confirmation is unrecorded. |
| Benchmark | 50% ingestion, 30% usage and 20% quota status | Confirm the full workload and run it before CP4. |
| Recovery | RPO at most 24 h with a successful daily copy outside the DB volume. Restore within 10 min. | Confirm the targets and measure recovery before CP4. |
