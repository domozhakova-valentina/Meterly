# Meterly architecture

Valentina Domozhakova · CP4 · 22 December 2026

## 1. Overview

I used a modular monolith because registration, usage and quotas share the same data. One FastAPI application handles all three. Pydantic validates requests, SQLAlchemy runs the queries and Alembic manages the PostgreSQL schema.

## 2. System context

![D-01 — System context](diagrams/D-01-context.svg)

[Editable diagram](diagrams/D-01-context.drawio)

The operator sets up customers, meters and limits. The SaaS application records activity and checks the remaining allowance before deciding whether to accept another job.

## 3. Container architecture

![D-02 — Containers and modules](diagrams/D-02-containers.svg)

[Editable diagram](diagrams/D-02-containers.drawio)

| ID | Component | Responsibility | Requirements |
|---|---|---|---|
| C-01 | API and authentication | Validate API key, derive workspace, validate inputs, map errors, assign request ID | US-001–006 · NFR-001/003/005/007 |
| C-02 | Registry | Create and read customers and meters in the caller's workspace | US-001 |
| C-03 | Metering | Accept unique events, handle retries and conflicts, calculate usage and event breakdown | US-002–004 · NFR-002 |
| C-04 | Quotas | Store one active limit and report its status for the current UTC month | US-005–006 |
| C-05 | Persistence | Workspace-scoped queries, transactions, constraints and migrations | NFR-002/003/004 |
| C-06 | PostgreSQL | Store events and configuration | NFR-001/002/003/004/009 |
| C-07 | Delivery workflow | Build and check the image, publish it to GHCR and deploy it to `meterly-test` | NFR-006/008/009 |

The API passes the authenticated workspace to a service. The service applies the business rules and asks a repository to read or write the data. A successful write means the transaction has committed.

## 4. Database design

![D-04 — Entity relationship diagram](diagrams/D-04-erd.svg)

[Editable diagram](diagrams/D-04-erd.drawio)

### Entities and constraints

The seed assigns each demo workspace a UUID. The client chooses the other IDs, which are unique within a workspace. The [API guide](../api/api.md#requests) describes the allowed formats.

| Table | Columns (all NOT NULL) | Primary key and foreign keys | Other constraints |
|---|---|---|---|
| `workspaces` | `id UUID`, `name TEXT`, `api_key_hash CHAR(64)` | PK `id` | UNIQUE `api_key_hash` |
| `customers` | `workspace_id UUID`, `customer_id VARCHAR(128)` | PK `(workspace_id, customer_id)` · FK workspace | Local ID format |
| `meters` | `workspace_id UUID`, `meter_code VARCHAR(128)`, `unit VARCHAR(64)` | PK `(workspace_id, meter_code)` · FK workspace | The unit is fixed at creation |
| `usage_events` | `workspace_id UUID`, `event_id VARCHAR(128)`, `customer_id VARCHAR(128)`, `meter_code VARCHAR(128)`, `quantity BIGINT`, `occurred_at TIMESTAMPTZ`, `accepted_at TIMESTAMPTZ` | PK `(workspace_id, event_id)` · composite FKs to customer and meter | CHECK `quantity BETWEEN 1 AND 1000000000` |
| `quotas` | `workspace_id UUID`, `customer_id VARCHAR(128)`, `meter_code VARCHAR(128)`, `limit_value BIGINT`, `updated_at TIMESTAMPTZ` | PK `(workspace_id, customer_id, meter_code)` · composite FKs to customer and meter | CHECK `limit_value BETWEEN 0 AND 9007199254740991` |

The composite foreign keys include `workspace_id`. This prevents an event or quota from referencing a customer or meter in another workspace. The server sets `accepted_at` and `updated_at`. It converts event timestamps to UTC with microsecond precision.

### Idempotency and concurrency

The primary key `(workspace_id, event_id)` makes two simultaneous writes with the same ID safe. Both requests can pass the first lookup, but only one can insert a row.

1. The service validates the input and converts the timestamp to UTC. It looks up the event ID in the caller's workspace.
2. For an existing ID, it compares the customer, meter, quantity and time. A match returns `200 already_accepted`. A change returns `409 event_id_conflict`. This check comes first so a retry can succeed after month end.
3. For a new ID, the service checks the customer, meter and [time window](../api/api.md#record-an-event-and-retry-it). It uses `INSERT ... ON CONFLICT DO NOTHING RETURNING ...` in a READ COMMITTED transaction.
4. The successful insert commits and returns `201 accepted`. If another request inserted the row first, a new SELECT sees that row and the service repeats the comparison.
5. If the commit outcome is uncertain, the API returns 503. The client can retry with the same ID and payload.

### Queries and indexes

Primary keys support lookups within a workspace. The reporting index follows the same order as the filters and the sort.

```sql
CREATE INDEX ix_usage_events_reporting
    ON usage_events (workspace_id, customer_id, meter_code, occurred_at, event_id);
```

The [metering repository](../../src/meterly/repositories/metering.py) reads one workspace, customer, meter and UTC month in `occurred_at, event_id` order. The [service](../../src/meterly/services/metering.py) sums those rows and returns them in the report. An empty month gives zero. The total and the event list come from the same query.

The [quota repository](../../src/meterly/repositories/quotas.py) inserts or updates a single row per pair. It reads the limit and the sum of the current month's events in one SQL statement.

### Storage lifecycle

The [initial migration](../../migrations/versions/0001_initial.py) adds a trigger that prevents updates and deletes on accepted events. The project keeps all events in a named volume. The size of a monthly report grows with the number of matching events.

The seed creates two workspaces with different keys and some shared IDs. Tests insert historical events directly to check month boundaries.

## 5. Key workflows

### Event ingestion and safe retry

![D-05 — Event ingestion and safe retry](diagrams/D-05-ingest.svg)

[Editable diagram](diagrams/D-05-ingest.drawio)

### Conflicting event ID

![D-06 — Conflicting event ID](diagrams/D-06-conflict.svg)

[Editable diagram](diagrams/D-06-conflict.drawio)

A conflict leaves the original event in place.

## 6. Deployment and quality targets

![D-03 — Test deployment](diagrams/D-03-deployment.svg)

[Editable diagram](diagrams/D-03-deployment.drawio)

Compose starts PostgreSQL, applies the migration and then starts the API on `127.0.0.1:8000`. `/health` checks the API process. `/ready` also checks the database and the Alembic revision.

The [CI workflow](../../.github/workflows/quality.yml) publishes the checked image. The [runbook](../operations/runbook.md) covers deployment and recovery. See the [requirements](../requirements/nfr.md) and [measurements](../quality/report.md) for the test conditions.

## 7. Security and failure handling

- Each workspace has one key. The API derives the workspace from `X-API-Key`. PostgreSQL stores only its SHA-256 digest. To rotate a key, replace the digest and send the new key through a private channel.
- Every query filters by workspace. An ID that belongs only to another workspace returns the same 404 as an unknown ID. Shared IDs resolve to the caller's own records.
- The API logs the request ID, route, status and duration. The log omits keys, request bodies and customer IDs. The [API guide](../api/api.md#errors-and-retries) lists error codes and retry rules.
- The API listens on localhost and the database has no host port. External access requires TLS.

## 8. Design decisions

- [ADR-001 — Modular monolith](../adr/ADR-001-modular-monolith.md)
- [ADR-002 — PostgreSQL and event storage](../adr/ADR-002-postgresql.md)
- [ADR-003 — Synchronous REST](../adr/ADR-003-rest.md)
- [Traceability matrix](../requirements/traceability.md)
