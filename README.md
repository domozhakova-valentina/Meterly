# Meterly

I'm Valentina Domozhakova. I built Meterly as an individual project for the HSE Research and Development Seminar in Industrial Programming.

Meterly is a REST API for small SaaS teams. Suppose a customer gets 10 document processing jobs per month. The application sends an event when a job finishes. If the response gets lost, it can resend the same event. Meterly counts the job once, shows which jobs make up the monthly total and reports how many remain. The application decides what to do when the customer reaches the limit.

## Run locally

Start Docker Desktop and check that port 8000 is free. You need Docker Compose 2.24.4 or newer and Python 3.12. Run these commands in PowerShell from the repository root. The first command creates a database password in `.env` if the file is missing.

```powershell
python -c "import secrets; from pathlib import Path; p=Path('.env'); p.write_text('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n') if not p.exists() else None"
docker compose up --build -d --wait
python src/meterly/demo_keys.py
docker compose run --rm seed
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Compose starts PostgreSQL, runs the migrations and starts the API. Expect `ok` and `ready`. The seed creates two demo workspaces with separate keys in `.local/demo-keys.json`.

Open [Swagger UI](http://127.0.0.1:8000/docs) to try the [API examples](docs/api/api.md), or run the full smoke test with the key for workspace A.

```powershell
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
python scripts/smoke_api.py --full
Remove-Item Env:METERLY_API_KEY
```

The script creates a customer and a meter, retries an event and checks a limit of 10 at 8, 10 and 13 units of usage.

Stop the service with `docker compose down`. Compose keeps the database volume for the next run.

## Project and checkpoints

| Checkpoint | Version | Changes and results |
|---|---|---|
| CP1 — Requirements | [cp1](https://github.com/domozhakova-valentina/Meterly/tree/cp1), `28dd973533e10420ae1407c3bf4f5642084d42e4` | Product scope and acceptance criteria. [Product brief](docs/product/brief.md), [user story map](docs/requirements/usm.md), [stories](docs/requirements/stories.md), [non-functional requirements](docs/requirements/nfr.md), [backlog](docs/requirements/backlog.md) |
| CP2 — Architecture and skeleton | `4151579d73a7a4531474b72a1e6af8cde31bdbef` | Workspace access, event recording and monthly totals. [Architecture and decisions](docs/architecture/architecture.md), [OpenAPI](api/openapi.yaml), [API guide](docs/api/api.md), [test strategy](docs/quality/test-strategy.md), [local results](docs/quality/cp2-results.json) and [JUnit](docs/quality/cp2-junit.xml) |
| CP3 — MVP and quality | [cp3](https://github.com/domozhakova-valentina/Meterly/tree/cp3), `3e7d762ee232196fe0fda0509147343469144216` | Customer and meter registration and quotas. [CI and published image](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552), [tag checks](https://github.com/domozhakova-valentina/Meterly/actions/runs/49004588268) and [test mapping](docs/requirements/traceability.md) |
| CP4 — Release candidate | [Deployed build](#delivery-record), `84a6cd6c1dce7bce81202ab5993697d67f56ecbc` | Load, recovery and rollback tests. [Quality report](docs/quality/report.md), [acceptance protocol](docs/acceptance/psi.md), [runbook](docs/operations/runbook.md), [load test](docs/quality/load-test.md), [release notes](CHANGELOG.md) |

## Delivery record

The [CI run](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938) published this image from `84a6cd6`. The [deployment](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51954763779) on `meterly-test` passed readiness and the full smoke test. Deployment logs are in the private Meterly-deploy repository.

```text
ghcr.io/domozhakova-valentina/meterly@sha256:33d50cb3d92fda85c5cb3422fff417db6ee8acfa35031dec16ea685275264739
```

The [rollback test](docs/acceptance/psi.md#rollback-baseline) preserved the customer's usage and quota across both version changes. The load and recovery tests used the [earlier CP3 image](docs/quality/evidence/performance/image.txt). See the [quality report](docs/quality/report.md#release-acceptance-status) for the results by build.

## Individual contribution

| Work | My contribution | Verification |
|---|---|---|
| Requirements | I asked developers how they count usage and used their replies to choose the MVP scenarios. | [Discussion](docs/product/brief.md#4-initial-feedback) |
| Architecture and API | I designed the schema and the API, then implemented workspace access, safe retries and monthly reports. | [CP2 test results](docs/quality/cp2-results.json) |
| [MVP PR #2](https://github.com/domozhakova-valentina/Meterly/pull/2) | I added registration and quotas, tested access across workspaces and set up CI. | [Automated checks](docs/quality/report.md#automated-quality-checks) |
| [Documentation PR #3](https://github.com/domozhakova-valentina/Meterly/pull/3) and CP4 | I documented the tests, ran the load and recovery checks and switched between two images to check the rollback. | [Test results](docs/acceptance/psi.md) |
