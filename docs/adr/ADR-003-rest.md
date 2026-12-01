# ADR-003 — Synchronous REST API

**Status:** Implemented; supervisor review pending · **Version:** CP2 review · **Date:** 2026-12-01 · **Owner:** Valentina Domozhakova

## Context and drivers

Integrators need an understandable contract and an immediate outcome for event recording and quota reads. An accepted event must already be durable, and clients must recover from uncertain outcomes (BR-003/004; US-002–006; NFR-001/002/005/006).

## Alternatives

| Option | Benefits | Trade-offs |
|---|---|---|
| REST / JSON, synchronous | Widely accessible clients, simple OpenAPI/Swagger demo, immediate result | Request latency includes database work |
| Synchronous gRPC | Typed schema, efficient binary protocol | Client tooling and browser/demo integration require more setup |
| Asynchronous ingestion through a broker | Buffers bursts, decouples producers and consumers | Delayed counting and acknowledgment semantics, retry/reconciliation and extra operations |

## Decision

Use versioned REST `/v1` with workspace API keys and synchronous database transactions. Acknowledge new events only after commit; identical retries return an explicit successful replay, changed payloads return 409. Use the same event ID on retryable failures. Quota checks are advisory snapshots. No broker or external billing integration is needed. See [D-05](../architecture/diagrams/D-05-ingest.svg), [D-06](../architecture/diagrams/D-06-conflict.svg) and [OpenAPI](../../api/openapi.yaml).

## Consequences and reconsideration

The API is easy to call and test using standard HTTP tooling. Database outages affect availability, and callers must retry with backoff rather than assume a write failed. Revisit asynchronous ingestion only if measured bursts or latency targets require buffering and the product can tolerate delayed visibility. That would require a new contract for acceptance and processing status.
