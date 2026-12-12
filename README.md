# Meterly

A usage metering API for small B2B SaaS applications. Register a customer and meter, send usage
events and read the monthly total with the events behind it. Retrying an event with the same ID
and payload counts it once. The API also reports how much of a monthly quota is left. Billing
and payments are outside the project.

## Project and checkpoints

Individual coursework for the HSE University Research and Development Seminar in Industrial Programming.
Valentina Domozhakova owns the design, implementation, tests, documentation and delivery. The work is
AI-assisted.

| Checkpoint | Tag | Commit | Status |
|---|---|---|---|
| CP1 — Requirements | `cp1` | `28dd973533e10420ae1407c3bf4f5642084d42e4` | Completed |
| CP2 — Architecture and skeleton | — | [Historical record](#cp2-submission-record) | Local results recorded for the CP2 build. |
| CP3 — MVP and quality | — | [Delivery evidence](#cp3-delivery-evidence) | MVP, CI and test deployment verified. Submission tag pending. |
| CP4 — Release candidate | — | — | Planned |

## CP2 submission record

CP2 introduced the architecture, OpenAPI specification, PostgreSQL schema, workspace authentication
and the first working ingestion and usage flow. At commit `4151579d73a7a4531474b72a1e6af8cde31bdbef`,
70 tests passed locally. Line coverage was 91.99% for the application and 97.10% for the services.
The CP2 package was prepared on 1 December 2026. The CP2 tag and course decision are unrecorded.
[CP2 results](docs/quality/cp2-results.json) · [JUnit](docs/quality/cp2-junit.xml) · [CP2 demo](docs/defense/cp2.md)

## CP3 delivery evidence

CP3 adds the customer and meter API, monthly quotas, stronger CI checks and automated delivery
to `meterly-test`. The verified build passed 85 tests. On 13 December 2026 (Hong Kong time),
the deployment job ran the published image and passed readiness and the full smoke test.

| Item | Recorded result |
|---|---|
| Deployed source | `46f8d11cb65bafc54bb762cdf8f92c0d1ff7b87d` |
| CI and image publication | [Successful run on main](https://github.com/domozhakova-valentina/Meterly/actions/runs/48991396858) and [quality reports](https://github.com/domozhakova-valentina/Meterly/actions/runs/48991396858/artifacts/16623987710) |
| Published image | `ghcr.io/domozhakova-valentina/meterly@sha256:cf2778273ce0083cbfa5de03967e7a3fbb7db9e01389ca72147611817437587d` |
| Test deployment | [Successful deployment run](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/48998610696) and [deployment report](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/48998610696/artifacts/16627182075). These links require access to the private deployment repository. |
| Review package | [Quality report](docs/quality/report.md), [draft acceptance procedure and trial](docs/acceptance/psi.md), [demo plan](docs/defense/cp3.md), [release notes](CHANGELOG.md) |

The first hosted run on the work branch is available as [CI run #1](https://github.com/domozhakova-valentina/Meterly/actions/runs/48985748402).

## Run locally

Requires Docker with Compose >=2.24.4 and Python 3.12 for the standard-library demo scripts.
The API image uses Python 3.12.16 on Alpine 3.25. The database image uses PostgreSQL 17.7.
Python dependencies are fixed in `uv.lock`.
Commands below use PowerShell from the repository root.

Create a local password without replacing an existing `.env`, then start the service:

```powershell
python -c "import secrets; from pathlib import Path; p=Path('.env'); p.write_text('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n') if not p.exists() else None"
docker compose up --build -d --wait
```

Compose starts PostgreSQL, runs Alembic migrations, then starts the API.
The API binds to **127.0.0.1:8000**; PostgreSQL has no public host port.
Database files stay in the named volume when containers stop.

Provision demo data and check readiness:

```powershell
python src/meterly/demo_keys.py
docker compose run --rm seed
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Expect `ok` and `ready`. Open [Swagger](http://127.0.0.1:8000/docs) to call the API interactively.
Seed creates two workspaces with overlapping `c1/requests` IDs and different keys, plus
workspace-specific customer/meter pairs for isolation tests. Repeating seed preserves data and
keys. It does not insert events or rotate credentials.

Keys stay in ignored `.local/demo-keys.json`; only SHA-256 digests enter PostgreSQL.
Keep that file while reusing the demo database. Select a key and run the demo:

```powershell
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
python scripts/smoke_api.py --full
Remove-Item Env:METERLY_API_KEY
```

The smoke script registers a fresh customer and meter, records and retries an event, and checks
quota status below, at and above the limit. Use a demo workspace. See the [API guide](docs/api/api.md)
for endpoints and examples.

Stop with `docker compose down` to retain data. For startup failures, inspect:

```powershell
docker compose ps -a
docker compose logs --tail 100 migrate api db
```

A package-download timeout during build requires working access to PyPI; the image sets a
180-second timeout. An unavailable DB or incompatible migration makes `/ready` return 503.
Request logs contain ID, route template, status and duration, without keys, bodies or entity IDs.

## Development and tests

Use regular CPython 3.12.12 and uv 0.9.13:

```powershell
uv python install 3.12.12
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy
```

Tests need a separate disposable PostgreSQL database:

```powershell
$env:METERLY_TEST_DB_PASSWORD = python -c "import secrets; print(secrets.token_hex(32))"
docker run --detach --rm --name meterly-test-db --publish 127.0.0.1:55432:5432 --env POSTGRES_DB=meterly_test --env POSTGRES_USER=meterly_test --env POSTGRES_PASSWORD=$env:METERLY_TEST_DB_PASSWORD postgres:17.7-bookworm
docker exec meterly-test-db pg_isready -U meterly_test -d meterly_test
# Continue once pg_isready reports accepting connections.
$env:METERLY_TEST_DATABASE_URL = "postgresql+psycopg://meterly_test:$($env:METERLY_TEST_DB_PASSWORD)@127.0.0.1:55432/meterly_test"
uv run pytest --cov=meterly --cov-report=json:reports/coverage.json --cov-report=html:reports/htmlcov
docker stop meterly-test-db
```

Each database test creates and removes its own schema. Without the test URL integration tests
skip; that is not a complete run. Never use a production database.
For container checks, build once and let the checker create its own disposable stack:

```powershell
docker build -t meterly:quality .
python scripts/check_stack.py --image meterly:quality
```

The checker uses localhost port 18001 and leaves other Compose projects intact.
Native API development also works: set `DATABASE_URL`, run `uv run alembic upgrade head`,
then `uv run uvicorn meterly.main:create_app --factory --no-access-log`.

## Documentation and submission

| Document | Purpose |
|---|---|
| [Brief](docs/product/brief.md), [USM](docs/requirements/usm.md), [stories](docs/requirements/stories.md) | Problem, two MVP journeys and acceptance criteria |
| [NFRs](docs/requirements/nfr.md), [backlog](docs/requirements/backlog.md) | Quality targets, methods and delivery plan |
| [Architecture and decision records](docs/architecture/architecture.md) | Diagrams, data model and transactions |
| [OpenAPI](api/openapi.yaml), [API guide](docs/api/api.md) | Full MVP contract and implemented subset |
| [Traceability](docs/requirements/traceability.md) | Requirements, tests and evidence status |
| [Backlog](docs/requirements/backlog.md) | Work by checkpoint |
| [Test strategy](docs/quality/test-strategy.md), [quality report](docs/quality/report.md) | Test commands, hosted results and planned measurements |
| [CI](.github/workflows/ci.yml), [test deployment](deploy/cd-plan.md) | Build, checks, publication and delivery to the test stack |
| [Acceptance procedure](docs/acceptance/psi.md), [CP3 demo](docs/defense/cp3.md), [release notes](CHANGELOG.md) | Acceptance scenarios, trial results and presentation plan |
