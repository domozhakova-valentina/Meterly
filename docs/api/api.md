# Meterly — API Contract and Examples

**Owner:** Valentina Domozhakova · **Version:** CP3 · **Status:** MVP API verified in CI.

The [OpenAPI 3.1 contract](../../api/openapi.yaml) describes the endpoints and response formats.
Follow the [README](../../README.md#run-locally) to start the service and load demo data.

## 1. Common rules

The local base URL is `http://127.0.0.1:8000`. Send `X-API-Key` with `/v1` requests and use JSON for writes. `GET /health` and `GET /ready` are public. Every response has `X-Request-ID`. Errors also include `error`, `message` and `request_id` in the body. An ID outside the caller's workspace returns the same `404` as an unknown ID. Shared IDs resolve to the caller's own records.

Local IDs are case-sensitive and have 1–128 characters. Start with an ASCII letter or digit. The rest can also contain dots, underscores or hyphens. Meter units follow the same rule with a 64-character limit. JSON request bodies are limited to 16 KiB. Extra fields and non-integer quantities or limits return `422`.

Timestamps require a timezone offset or `Z` and can include up to six fractional digits. New events must fall in the server's current UTC month and can be at most 60 seconds ahead. Identical accepted events can be retried after month end. `month=YYYY-MM` accepts the current and earlier UTC months in years 0001–9998. The report includes the first instant of the month and excludes the first instant of the next month. It returns the full breakdown without pagination.

| Operation | Method and path | Story |
|---|---|---|
| Register or read a customer | `POST /v1/customers` and `GET /v1/customers/{customer_id}` | US-001 |
| Register or read a meter | `POST /v1/meters` and `GET /v1/meters/{meter_code}` | US-001 |
| Record or retry an event | `POST /v1/events` | US-002/003 |
| Read monthly usage | `GET /v1/usage` with `customer_id`, `meter_code` and `month` | US-004 |
| Set or read a quota | `PUT` or `GET /v1/quotas/{customer_id}/{meter_code}` | US-005 |
| Check quota status | `GET /v1/quotas/{customer_id}/{meter_code}/status` | US-006 |
| Check liveness or readiness | `GET /health` and `GET /ready` | Operations |

## 2. Record an event and check usage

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

## 3. Register customers and meters

In a seeded demo workspace, use fresh identifiers. `POST /v1/customers` with
`{"customer_id":"new-client"}` and `POST /v1/meters` with
`{"meter_code":"new-tasks","unit":"task"}` each return 201 and the created record. Retrieve
them with `GET /v1/customers/new-client` and `GET /v1/meters/new-tasks`, or use them in an event.
Duplicate creation returns 409. Reading an unknown or foreign-only ID returns 404.

### Monthly quota examples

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
python scripts/smoke_api.py --full
Remove-Item Env:METERLY_API_KEY
```

The default call sequence checks liveness/readiness, an initial total, new event, replay, changed-payload
conflict, invalid quantity and final total/breakdown. It uses a fresh event ID per run in the seeded
workspace. For `--full`, the script registers a fresh customer and meter, checks the unconfigured
state, sets a limit and verifies status below, at and above the limit. Run either mode in a demo
workspace. The script uses only the Python standard library.
