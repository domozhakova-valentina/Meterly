# Meterly — API Contract and Examples

**Owner:** Valentina Domozhakova · **Version:** CP2 implementation · 2026-11-30 · **Status:** CP2 four-operation subset implemented; full MVP contract includes planned CP3 operations.

Machine-readable source: [OpenAPI 3.1](../../api/openapi.yaml). The specification defines the full MVP, including CP3 endpoints. Runtime Swagger lists only implemented operations. Shared error descriptions live in OpenAPI components.responses to avoid repeating them for every operation.

The runtime exposes public `GET /health`, `GET /ready`, and authenticated `POST /v1/events`,
`GET /v1/usage`. Every response carries `X-Request-ID`. Swagger describes only this subset.
Follow [README](../../README.md) for startup, seed and smoke commands. The default smoke collection
has passed against native Uvicorn/PostgreSQL; `--full` remains CP3.

## 1. Common rules

Base URL: `http://localhost:8000` (local teaching deployment only). Use `/v1` for all domain endpoints, JSON and `X-API-Key: <provisioned key>`. `GET /health` and `GET /ready` are public and minimal. Each response includes `X-Request-ID`; error bodies have `error`, `message`, `request_id`. Unknown or foreign-only IDs are indistinguishable (404). If an ID also exists in the caller's workspace, it refers to that local entity.

All local IDs are case-sensitive, 1–128 ASCII characters (letters, digits, `.`, `_`, `-`; first character alphanumeric); units max 64. JSON write bodies max 16 KiB; unknown fields and non-integer quantity/limit values are rejected. No batch or delete operations. No explicit per-tenant rate limit in MVP; benchmark load is not an admission quota. Use UTC instants with at most six fractional digits and a timezone offset. New events can be at most 60 seconds ahead and must be in the server's current UTC month; identical accepted IDs may be replayed after month end. For reporting, `month=YYYY-MM` (years 0001–9998, not future) defines a half-open UTC period. No pagination in MVP: the complete breakdown is returned, without truncation. Revisit after performance testing.

| Operation | Method / path | Story | Planned implementation |
|---|---|---|---|
| Register / read customer | POST `/v1/customers`; GET `/v1/customers/{customer_id}` | US-001 | CP3 (seed for CP2) |
| Register / read meter | POST `/v1/meters`; GET `/v1/meters/{meter_code}` | US-001 | CP3 (seed for CP2) |
| Record / retry event | POST `/v1/events` | US-002/003 | CP2 |
| Monthly usage | GET `/v1/usage?customer_id=c1&meter_code=requests&month=YYYY-MM` | US-004 | CP2 |
| Set / read quota | PUT / GET `/v1/quotas/{customer_id}/{meter_code}` | US-005 | CP3 |
| Check quota | GET `/v1/quotas/{customer_id}/{meter_code}/status` | US-006 | CP3 |
| Liveness / readiness | GET `/health`; GET `/ready` | Operations | CP2 |

## 2. CP2 example: ingestion → persistence → usage

Seed a workspace with `c1` and `requests` (unit `request`). Set the key in the environment rather than committing it. Use a fresh event ID and a current UTC timestamp. Examples below are illustrative; the executable script uses dynamic time and IDs.

`POST /v1/events`

```json
{"event_id":"e1","customer_id":"c1","meter_code":"requests","quantity":5,"timestamp":"2026-11-30T09:00:00Z"}
```

New event: `201 Created` → `{"event_id":"e1","status":"accepted","quantity":5}`.

Identical retry: `200 OK` → `{"event_id":"e1","status":"already_accepted","quantity":5}`. The total does not change.

Same ID with `quantity=9`: `409 Conflict` →

```json
{"error":"event_id_conflict","message":"Event ID already exists with different canonical payload.","request_id":"123e4567-e89b-12d3-a456-426614174000"}
```

`GET /v1/usage?customer_id=c1&meter_code=requests&month=2026-11` returns (assuming this is the only matching event):

```json
{"customer_id":"c1","meter_code":"requests","month":"2026-11","period_start":"2026-11-01T00:00:00Z","period_end":"2026-12-01T00:00:00Z","used":5,"events":[{"event_id":"e1","quantity":5,"timestamp":"2026-11-30T09:00:00Z"}]}
```

## 3. CP3 examples: setup and quotas

`POST /v1/customers` with `{"customer_id":"c1"}` returns 201 and the created customer. `POST /v1/meters` with `{"meter_code":"requests","unit":"request"}` returns 201 and the created meter. Duplicate creation returns 409; retrieve by GET using the same local ID.

`PUT /v1/quotas/c1/requests` with `{"limit":10}` returns 200 and `{"customer_id":"c1","meter_code":"requests","limit":10}`. A subsequent GET on the same path returns that policy; a missing policy returns 404.

`GET /v1/quotas/c1/requests/status` returns 200:

```json
{"customer_id":"c1","meter_code":"requests","period_start":"2026-11-01T00:00:00Z","period_end":"2026-12-01T00:00:00Z","status":"configured","used":5,"limit":10,"remaining":5,"reached":false}
```

At `used=10` or above, `remaining=0` and `reached=true`. Zero limit is reached even at zero consumption. If a quota is missing, the response still includes usage and period, with `status="not_configured"` and `limit`, `remaining`, `reached` all null. Meterly never prevents the client from submitting additional usage.

## 4. Errors and retry policy

| HTTP | Error code | Client action |
|---|---|---|
| 401 | `invalid_api_key` | Correct credentials; no blind retry |
| 404 | `not_found` | Check local entity or configured policy |
| 409 | `duplicate_customer`, `duplicate_meter`, `event_id_conflict` | Resolve conflict; never change an existing event ID's payload |
| 413 | `payload_too_large` | Reduce input |
| 415 | `unsupported_media_type` | Send JSON |
| 422 | `validation_error`, `event_time_out_of_range` | Correct input; do not insert a new historical event |
| 503 | `service_unavailable` | Retry with backoff and the same event ID/payload; a timed-out or uncertain commit may have succeeded |
| 500 | `internal_error` | Investigate request ID; retry event only with the same ID and payload |

A network timeout is not proof of a failed write. Use capped exponential backoff with jitter for transient errors; never generate a new ID for a retry. The server returns 201 only after committing the event. No strict delivery guarantee is made for events that are never successfully submitted.

## 5. Runnable call collection

After startup and provisioning, run from repository root (PowerShell example):

```powershell
$env:METERLY_API_KEY = '<your locally provisioned demo key>'
python scripts/smoke_api.py
```

The default call sequence checks liveness/readiness, an initial total, new event, replay, changed-payload conflict, invalid quantity and final total/breakdown. It uses a fresh ID per run; run against an isolated seeded workspace with no concurrent producer. Optional `--full` adds quota checks and requires CP3 quota endpoints (it updates the demo quota). No external Python dependencies are required. The default sequence passed on 2026-11-30 with native Uvicorn and PostgreSQL 17.7.
