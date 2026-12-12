# Meterly CP2 defense scenario

Owner: Valentina Domozhakova. Version: CP2, 2026-12-01.
Status: prepared for owner rehearsal; checkpoint acceptance is not recorded.

The submission key and measured implementation revision are recorded once in README.
Use current UTC timestamps and fresh event IDs; the smoke script generates them automatically.

## Preparation

Follow README startup and provisioning. For the existing local teaching stack, consistently use
the project name below; a different project name selects a different database volume.
Only one stack may bind localhost port 8000 at a time.

```powershell
docker compose -p meterly-check up -d --no-build
python src/meterly/demo_keys.py
docker compose -p meterly-check run --rm seed
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
docker compose -p meterly-check ps -a
```

Seed is explicit, repeatable and necessary for a new database. Liveness/readiness alone do not
create demo workspaces. Keep keys private; do not show their file contents on screen.
Have the diagrams, source code, local results and any available hosted CI evidence open.

## Minutes 0–5: result and design

1. State the user problem: reliable, explainable usage accounting for a SaaS application.
2. Show the two MVP journeys in the USM. CP2 implements event accounting; quotas follow in CP3.
3. Show D-02 and D-04: one FastAPI service, PostgreSQL, workspace-scoped keys and relationships.
4. Explain the event primary key and transaction sequence in D-05/D-06: new 201 after commit,
   identical retry 200, changed canonical payload 409; accepted data is not overwritten.
5. Explain one rejected alternative from ADR-001: microservices add deployment/network complexity
   without a measured need in this individual project.
6. Show test strategy and results: 70 passing tests; 91.99% application line coverage. Explain
   that coverage and local success do not prove every future MVP/NFR scenario.

## Minutes 5–8: working slice

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
python scripts/smoke_api.py
```

Explain the output in order: health/readiness 200; expected 401 without a key; initial usage 200;
event 201; replay 200; conflict 409; invalid quantity 422; final usage 200 with reconciled detail.
The first 401 is a negative test, not a failed demo. Swagger is at localhost:8000/docs and lists
only four implemented operations.

For clean-environment evidence, show the isolated stack check result. It starts its own database,
applies migrations, seeds twice, checks restart persistence and simulates a stopped database.
For the final submission, show the actual green GitHub Actions run and artifacts for its SHA,
plus the deliberately failing check. No hosted run is currently recorded for this package;
do not present the workflow file or local logs as a completed hosted execution.

## Minutes 8–10: likely questions

| Question | Explanation |
|---|---|
| Why keep events rather than only a counter? | Events explain the total and provide a durable idempotency record. |
| What prevents concurrent double counting? | The composite database key and INSERT ON CONFLICT, followed by a separate READ COMMITTED SELECT. |
| What if commit succeeded but its response was lost? | Return a retryable failure; the client repeats the same ID/payload and receives a replay result. |
| Why can an old event be replayed? | Existing canonical records are compared before applying the time policy for new events. |
| How is workspace isolation enforced? | The API key selects the workspace; queries use that ID and composite FKs reject cross-workspace references. |
| Does quota status block work? | No. The future endpoint is advisory; the host application applies its policy. |

The owner should be able to explain routes, service rules, repository queries and the tests.
The implementation is AI-assisted; final responsibility remains with the project owner.
