# Meterly live demo

Owner: Valentina Domozhakova. Version: CP4.

## Preparation

Start the service and seed demo workspaces using the [README](../../README.md#run-locally). Open Swagger at `http://127.0.0.1:8000/docs` and authorize using the first workspace's local key. Use a fresh customer, meter and event ID. Use a timestamp in the current UTC month.

## Walkthrough (5 minutes)

A SaaS provider gives one of its customers an allowance of ten processing jobs per month.

| Step | API call | Expected result |
|---|---|---|
| 1. Register the customer and meter | `POST /v1/customers`, `POST /v1/meters` | Both return 201. |
| 2. Set a limit of 10 | `PUT /v1/quotas/{customer}/{meter}` | Limit 10. |
| 3. Record eight jobs | `POST /v1/events`, quantity 8 | Accepted (201). |
| 4. Repeat the same request | `POST /v1/events`, same ID and payload | Already accepted (200). |
| 5. Change the quantity using that ID | `POST /v1/events`, same ID, quantity 9 | Conflict (409). |
| 6. Read monthly usage and quota | `GET /v1/usage` and quota status | One event contributes 8. Remaining 2, reached false. |
| 7. Record a fresh event of 2 | Event and quota status | Used 10, remaining 0, reached true. |
| 8. Record a fresh event of 3 | Event and quota status | Used 13, remaining 0, reached true. |

Show the response bodies and explain how unique event IDs prevent double counting. The host application uses the reported quota to make its own access decision.

Request formats are in the [API guide](../api/api.md). The [full smoke script](../../scripts/smoke_api.py) automates this flow using fresh IDs.

## Technical evidence

Show the [architecture diagram](../architecture/diagrams/D-02-containers.svg), [CI run](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552) and [quality report](../quality/report.md). For an operational demo, use the [runbook](../operations/runbook.md) and its recovery instructions.
