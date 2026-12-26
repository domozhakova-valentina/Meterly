# ADR-001 — Modular monolith

Valentina Domozhakova · 1 December 2026 · Implemented in CP4

## Why one application

I needed to implement six stories on my own. Recording an event depends on the registry, and checking a quota depends on usage. I wanted to test each part separately and run the whole service with one command.

US-001–006 · NFR-002/003/006/008/009

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| Single set of handlers | Quick to build | Handlers can repeat the same rules and are harder to test in isolation |
| Modular monolith | One deployment with separate modules | The modules scale together |
| Microservices | Independent deployments and scaling | More services to deploy and more ways for a request to fail |

## Decision

I chose one FastAPI application and one PostgreSQL database. The registry, metering and quota modules each have their own service functions. The HTTP handlers call those functions and share authentication and database access. See [D-02](../architecture/diagrams/D-02-containers.svg).

## Trade-off

One image keeps local setup and CI simple. A process failure affects all three modules, and they scale together. The [load test](../quality/report.md#performance-and-resources) stayed within the container limits.
