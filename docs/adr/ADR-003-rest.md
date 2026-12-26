# ADR-003 — Synchronous REST API

Valentina Domozhakova · 1 December 2026 · Implemented in CP4

## Why a synchronous API

The application needs to know whether Meterly saved an event before it checks the customer's remaining allowance. I wanted a developer to be able to try both requests in a browser.

BR-003/004 · US-002–006 · NFR-001/002/005/006

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| REST / JSON, synchronous | A developer can use Swagger or any HTTP client | Request latency includes database work |
| Synchronous gRPC | Typed schema, efficient binary protocol | Trying a request in a browser takes extra setup |
| Asynchronous ingestion through a broker | A queue absorbs traffic spikes | A separate service must process events and report their status |

## Decision

I chose REST with JSON under `/v1` and one API key per workspace. The server returns 201 after PostgreSQL commits the event. An identical retry returns 200, while a changed payload returns 409. The client can use the same ID after a timeout.

The [OpenAPI contract](../../api/openapi.yaml) describes each response. [D-05](../architecture/diagrams/D-05-ingest.svg) shows a successful write and [D-06](../architecture/diagrams/D-06-conflict.svg) shows a conflict.

## Trade-off

The client waits for the database. During an outage, the API returns 503. A queue could absorb bursts, but then the client would need a separate way to check when an event had been counted.
