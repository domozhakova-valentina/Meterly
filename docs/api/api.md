# Meterly API guide

Valentina Domozhakova · CP4 · [OpenAPI 3.1](../../api/openapi.yaml)

Start the service and seed the demo workspaces using the [README](../../README.md#run-locally). In [Swagger UI](http://127.0.0.1:8000/docs), choose **Authorize** and paste the value of `workspace_a` from `.local/demo-keys.json`. The PowerShell examples below read the same key directly.

## Requests

Use `X-API-Key` for all `/v1` requests. The key selects the workspace. `/health` and `/ready` are public. Each response includes an `X-Request-ID` header. Error bodies contain `error`, `message` and `request_id`.

| Operation | Method and path | Story |
|---|---|---|
| Register or read a customer | `POST /v1/customers` and `GET /v1/customers/{customer_id}` | US-001 |
| Register or read a meter | `POST /v1/meters` and `GET /v1/meters/{meter_code}` | US-001 |
| Record or retry an event | `POST /v1/events` | US-002/003 |
| Read monthly usage | `GET /v1/usage` with `customer_id`, `meter_code` and `month` | US-004 |
| Set or read a quota | `PUT` or `GET` on `/v1/quotas/{customer_id}/{meter_code}` | US-005 |
| Check quota status | `GET /v1/quotas/{customer_id}/{meter_code}/status` | US-006 |
| Check liveness or readiness | `GET /health` and `GET /ready` | Operations |

Use JSON for writes. Bodies can be up to 16 KiB. The API rejects extra fields. IDs are case-sensitive and have 1–128 characters. Start with an ASCII letter or digit. The remaining characters can also include dots, underscores and hyphens. Meter units follow the same rule with a 64-character limit.

## Record an event and retry it

The seed creates customer `c1` and meter `requests`. This example generates a fresh ID and a UTC timestamp once, then sends the same JSON twice.

```powershell
$base = 'http://127.0.0.1:8000/v1'
$headers = @{'X-API-Key' = (Get-Content .local/demo-keys.json -Raw | ConvertFrom-Json).workspace_a}
$event = @{
    event_id = [guid]::NewGuid().ToString()
    customer_id = 'c1'
    meter_code = 'requests'
    quantity = 5
    timestamp = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fff'Z'")
}
$body = $event | ConvertTo-Json
Invoke-RestMethod "$base/events" -Method Post -Headers $headers -ContentType 'application/json' -Body $body
Invoke-RestMethod "$base/events" -Method Post -Headers $headers -ContentType 'application/json' -Body $body
```

The first request returns 201 with `status=accepted`. The second returns 200 with `status=already_accepted`. Both responses show the same `event_id` and `quantity=5`. Sending a different quantity with that ID returns `409 event_id_conflict`.

Use an integer quantity from 1 to 1,000,000,000. Timestamps need `Z` or a UTC offset and allow up to six fractional digits. New events must fall in the current UTC month and can be at most 60 seconds ahead of server time. An identical retry still works after month end.

## Read monthly usage

```powershell
$month = $event.timestamp.Substring(0, 7)
$report = Invoke-RestMethod "$base/usage?customer_id=c1&meter_code=requests&month=$month" -Headers $headers
$report.used
$report.events
```

On a fresh database, `used` is 5 and the list contains one event. Each entry has an ID, quantity and timestamp. The sum of all quantities equals `used`. Running the example again adds another 5 units with a new ID.

Use `YYYY-MM` for the current or an earlier UTC month in years 0001–9998. The report includes `period_start` and excludes `period_end`. It returns all matching events in one response.

## Register a customer and a meter

Use fresh IDs. Send `{"customer_id":"new-client"}` to `POST /v1/customers` and `{"meter_code":"new-tasks","unit":"task"}` to `POST /v1/meters`. Both return 201 with the new record. Read them with `GET /v1/customers/new-client` and `GET /v1/meters/new-tasks`.

## Set a quota and check the balance

```powershell
$quota = "$base/quotas/c1/requests"
Invoke-RestMethod $quota -Method Put -Headers $headers -ContentType 'application/json' -Body '{"limit":10}'
Invoke-RestMethod $quota -Headers $headers
Invoke-RestMethod "$quota/status" -Headers $headers
```

The write and read return 200 with the customer, meter and limit. A new `PUT` replaces the old limit. Use an integer from 0 to 9,007,199,254,740,991.

With just the 5-unit event, the status shows `configured`, `used=5`, `limit=10`, `remaining=5` and `reached=false`. At 10 or more units, `remaining` is 0 and `reached` is true. A zero limit is reached immediately. Meterly continues to accept events.

Without a quota, the direct read returns 404. The status request still returns 200 with `not_configured`, the current usage and the period. The `limit`, `remaining` and `reached` fields are null.

## Errors and retries

| HTTP | Error code | Client action |
|---|---|---|
| 401 | `invalid_api_key` | Check the workspace key |
| 404 | `not_found` | Check the ID and workspace, or check whether a quota exists |
| 409 | `duplicate_customer`, `duplicate_meter`, `event_id_conflict` | Check the existing record or compare the event payload with the original |
| 413 | `payload_too_large` | Reduce input |
| 415 | `unsupported_media_type` | Send JSON |
| 422 | `validation_error`, `event_time_out_of_range` | Check the input fields and UTC timestamp |
| 503 | `service_unavailable` | Retry with the same event ID and payload |
| 500 | `internal_error` | Look up the request ID in the logs |

A write may have succeeded even if the connection timed out. For a temporary failure, retry with the original ID and payload. Increase the delay between attempts up to a fixed maximum and add a small random delay to spread out retries.
