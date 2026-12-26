# ADR-002 — Storing usage events in PostgreSQL

Valentina Domozhakova · 1 December 2026 · Implemented in CP4

## Why store events

A customer can ask why their report shows 12 jobs. A counter alone cannot answer that question. I also needed to handle two requests arriving at the same time with the same ID.

R-01–07 · BR-001/002/003 · NFR-001/002/003/004

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| PostgreSQL events | The database enforces unique IDs and checks references | Reports take longer as the event list grows |
| Document database (MongoDB) | Flexible schema, unique indexes and transaction support | Related entity constraints and consistency checks require more application logic |
| Redis counters as primary store | Fast increments and simple reads | Needs separate event history and retry handling |

## Decision

I chose PostgreSQL. Each accepted event has a primary key made up of `workspace_id` and `event_id`. When two inserts compete for the same key, only one succeeds. The service compares the other request with the stored event to tell a retry from a conflict.

The [data model](../architecture/architecture.md#4-database-design) uses composite foreign keys to keep customers and meters in the correct workspace. SQLAlchemy handles queries and Alembic manages migrations. See [D-04](../architecture/diagrams/D-04-erd.svg).

## Trade-off

Meterly calculates the total from the events it returns. This keeps the total and the list in sync. The cost is more storage and longer reports as traffic grows. The [load test](../quality/report.md#performance-and-resources) met the targets without a separate counter.
