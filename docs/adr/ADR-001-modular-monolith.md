# ADR-001 — Modular monolith

**Status:** Implemented · **Decision date:** 2026-12-01 · **Owner:** Valentina Domozhakova

## Context and drivers

Meterly has six MVP stories and one developer. Event ingestion depends on customer/meter setup, and quota status depends on usage. The key priorities are correct counting, tenant isolation, reproducible deployment and testability (US-001–006; NFR-002/003/006/008/009).

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| Unstructured monolith | Fast initial implementation | Business rules can become duplicated across handlers; harder to test independently |
| Modular monolith | One deployment and database, explicit module boundaries | Modules share a process and cannot scale independently |
| Microservices | Independent deployments and scaling | Network failures, cross-service consistency, more containers and operational overhead |

## Decision

Use one FastAPI application organized around Registry, Metering and Quotas, with shared authentication and persistence infrastructure. Modules expose application services; HTTP handlers delegate business rules. Use one PostgreSQL database. See [D-02](../architecture/diagrams/D-02-containers.svg).

## Consequences and reconsideration

One deployable image makes local setup and CI easier. A process failure affects all modules, and they scale together. Revisit the design if measurements show a need to scale or release one module independently.
