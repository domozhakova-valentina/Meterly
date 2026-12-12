# ADR-002 — PostgreSQL as the source of truth

**Status:** Implemented; supervisor review pending · **Version:** CP2 review · **Date:** 2026-12-01 · **Owner:** Valentina Domozhakova

## Context and drivers

Meterly must prevent double counting during concurrent retries, retain the events behind totals, and isolate customer data. Quotas are related to customers and meters (R-01–07; BR-001/002/003; NFR-001/002/003/004).

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| PostgreSQL event ledger | Composite keys, transactional uniqueness, relational integrity, SQL aggregation | Raw-event reads and storage grow with traffic |
| Document database (MongoDB) | Flexible schema, unique indexes and transaction support | Related entity constraints and consistency checks require more application logic |
| Redis counters as primary store | Fast increments and simple reads | Durable event history, deduplication and recovery need additional design; counter alone cannot explain totals |

## Decision

Persist immutable accepted events in PostgreSQL with `(workspace_id, event_id)` as primary key, use composite FKs and scoped queries, and compute totals on demand. Do not maintain a second materialized counter in MVP. Use SQLAlchemy and Alembic. Use transactional insert-on-conflict and canonical payload comparison. See [D-04](../architecture/diagrams/D-04-erd.svg) and [data model](../architecture/architecture.md#4-database-design).

## Consequences and reconsideration

Counting has a single auditable source; retries cannot create duplicate rows. Storage grows with events, and large breakdowns may become expensive. Verify performance under NFR-001 before introducing cached or pre-aggregated totals; revisit if the agreed p95 or storage budget cannot be met with the reporting index. Backup/restore is required; a named volume alone is not a backup.
