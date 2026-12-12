# Meterly

A usage metering API for small B2B SaaS applications. It records consumption once, even when
a client retries, and returns monthly totals with the events behind them.

Meterly counts usage, not money. Billing and payments are outside the project.
The MVP API supports customer and meter registration, accurate usage accounting and advisory monthly quotas.

## Project and checkpoints

Individual coursework, HSE University, Research and Development Seminar — Industrial Programming.
**Developer:** Valentina Domozhakova. Responsible for requirements, architecture, implementation,
tests, documentation and delivery. The implementation is AI-assisted and requires owner review.

| Checkpoint | Tag | Commit | Status |
|---|---|---|---|
| CP1 — Requirements | `cp1` | `28dd973533e10420ae1407c3bf4f5642084d42e4` | Completed |
| CP2 — Architecture and skeleton | Not created | [Submission record](#cp2-submission-record) | Package prepared; hosted CI and supervisor decision not recorded |
| CP3 — MVP and quality | — | [CI evidence](#cp3-ci-evidence) | MVP API implemented; hosted CI passed; test deployment pending |
| CP4 — Release candidate | — | — | Planned |

CP1 contains the brief, stories, USM, NFRs and backlog. CP2 adds architecture/ADRs, OpenAPI,
PostgreSQL migrations, the event/usage API, Docker Compose, tests and a CI workflow.
CP2 work is recorded on `feat/cp2-foundation`. CP3 work is on `feat/cp3-mvp`.

## CP2 submission record

**Submission key:** `SUBMISSION_KEY`

Owner: Valentina Domozhakova. Package date: 2026-12-01.
Implementation/test commit: `4151579d73a7a4531474b72a1e6af8cde31bdbef`.
The submission key identifies the final submitted package; it does not replace this measured
implementation revision or imply checkpoint acceptance.

| Item | Recorded result |
|---|---|
| Scope | Four CP2 operations: health, readiness, recordEvent, getUsage |
| Local verification | 70 tests passed; Ruff, Mypy, wheel and Docker builds passed |
| Coverage | 91.99% application lines; 97.10% services lines |
| Container verification | Source-only build, migrations, repeated seed, HTTP smoke, restart persistence and DB outage passed |
| Evidence | [Machine-readable results](docs/quality/cp2-results.json), [test strategy](docs/quality/test-strategy.md), [traceability](docs/requirements/traceability.md) |
| CI | [Workflow included](.github/workflows/ci.yml); no hosted runs for the work branch as checked on 2026-12-01 |
| Review | Local self-review completed; no owner/supervisor approval recorded |
| Submission tag | Not created; the existing cp1 tag is preserved |
| Supervisor decision | Not recorded; open design confirmations remain in architecture section 8 |

Changes since CP1: added the architecture with six editable/exported diagrams and three ADRs,
the full MVP API contract, PostgreSQL schema/migration, workspace authentication, transactional
ingestion with safe retry, monthly reporting, reproducible provisioning, containers and quality
checks. Public registry/quota APIs and actual CD belong to CP3.

The documentation package is complete for review. Formal CP2 acceptance still requires a green
hosted CI run and failing-check demonstration on the submitted version, the review/design
confirmations, and an immutable submission tag. [Defense scenario](docs/defense/cp2.md).

## CP3 CI evidence

Commit `9eb7010c7326f7ae7dd4c3febd11d2d85fb59e3d` on `feat/cp3-mvp` passed hosted CI.
See [CI run #1](https://github.com/domozhakova-valentina/Meterly/actions/runs/48985748402),
the [quality job logs](https://github.com/domozhakova-valentina/Meterly/actions/runs/48985748402/job/150668706367)
and the [quality reports artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/48985748402/artifacts/16621561697).
On pushes to `main`, CI publishes the verified image to GHCR and records its digest in
`published-image.txt` in the quality artifact. Test deployment and the `cp3` tag are pending.

## Run locally

Requires Docker with Compose >=2.24.4 and Python 3.12 for the standard-library demo scripts.
The API image uses Python 3.12.16 on Alpine 3.25. The database image uses PostgreSQL 17.7.
Python dependencies are fixed in `uv.lock`.
Commands below use PowerShell from the repository root.

Create a local password without replacing an existing `.env`, then start the service:

```powershell
python -c "import secrets; from pathlib import Path; p=Path('.env'); p.write_text('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n') if not p.exists() else None"
docker compose up --build -d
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

Expected statuses: `ok` and `ready`. Swagger: http://127.0.0.1:8000/docs.
Seed creates two workspaces with overlapping `c1/requests` IDs and different keys, plus
workspace-specific customer/meter pairs for isolation tests. Repeating seed preserves data and
keys. It does not insert events or rotate credentials.

Keys stay in ignored `.local/demo-keys.json`; only SHA-256 digests enter PostgreSQL.
Keep that file while reusing the demo database. Select a key and run the demo:

```powershell
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
python scripts/smoke_api.py
```

The script checks ingestion, retry, conflict, invalid quantity and usage reconciliation.
Run it against an isolated demo workspace without another producer. Add `--full` to register a fresh
customer and meter and verify quota status below, at and above the limit.

| Implemented operation | Result |
|---|---|
| `GET /health` | Process liveness |
| `GET /ready` | Database connectivity and Alembic revision |
| `POST /v1/customers`, `GET /v1/customers/{customer_id}` | Register and read a customer in the authenticated workspace |
| `POST /v1/meters`, `GET /v1/meters/{meter_code}` | Register and read a meter in the authenticated workspace |
| `POST /v1/events` | 201 after commit; 200 for an identical retry; 409 for a changed payload |
| `GET /v1/usage` | Exact monthly total and complete ordered breakdown |
| `PUT /v1/quotas/{customer_id}/{meter_code}`, `GET /v1/quotas/{customer_id}/{meter_code}` | Store or read an active monthly limit |
| `GET /v1/quotas/{customer_id}/{meter_code}/status` | Current UTC month's usage and advisory quota status |

Domain endpoints require `X-API-Key`. See [API guide](docs/api/api.md) for fields and errors.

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
| [Architecture](docs/architecture/architecture.md), [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-002](docs/adr/ADR-002-postgresql.md), [ADR-003](docs/adr/ADR-003-rest.md) | Diagrams, model, transactions and decisions |
| [OpenAPI](api/openapi.yaml), [API guide](docs/api/api.md) | Full MVP contract and implemented subset |
| [Traceability](docs/requirements/traceability.md) | Requirements, tests and evidence status |
| [Test strategy](docs/quality/test-strategy.md) | Commands, coverage baseline and known verification limits |
| [CI](.github/workflows/ci.yml), [CD plan](deploy/cd-plan.md) | Checks, planned delivery and rollback |
| [CP2 results](docs/quality/cp2-results.json), [defense scenario](docs/defense/cp2.md) | Measured evidence and the 5/3/2-minute demonstration |

The submission record above is the single place for the submission key and readiness status.
Keep its measured source revision and evidence when assigning the final submission key/tag.

Production deployment, final load tests and backup/restore acceptance belong to later checkpoints
than the CP2 submission recorded above.
