# Meterly

**An API-first usage metering platform for B2B SaaS applications.**

## Overview

Meterly is a usage metering service designed to help SaaS teams track and aggregate customer usage, prevent double counting, and monitor usage quotas.

The platform focuses on **usage metering rather than billing or payment processing**.

### MVP Scope

The MVP focuses on two end-to-end scenarios:

1. **Usage event processing:** Ingest, validate, deduplicate, and aggregate customer usage events.
2. **Usage monitoring and quota management:** Configure usage limits, retrieve aggregated usage, and check quota status.

Detailed functional requirements, acceptance criteria, and scope boundaries are documented in the [Product Brief](docs/product/brief.md) and [User Stories](docs/requirements/stories.md).

## Project Information

- **Project type:** Individual coursework project
- **Course:** Research and Development Seminar — Industrial Programming
- **Institution:** HSE University
- **Developer:** Valentina Domozhakova
- **Responsibilities:** Product discovery, requirements specification, architecture, implementation, testing, documentation, and delivery.

## Documentation

| Document | Description |
|---|---|
| [Product Brief](docs/product/brief.md) | Problem, target users, value proposition, business requirements, MVP scope, and risks |
| [User Story Map](docs/requirements/usm.md) | User activities, stories, and release boundaries |
| [User Stories](docs/requirements/stories.md) | Functional requirements and acceptance criteria |
| [Non-Functional Requirements](docs/requirements/nfr.md) | Measurable quality requirements and verification plans |
| [Product Backlog](docs/requirements/backlog.md) | Prioritized tasks, estimates, ownership, and requirement references |
| [Architecture](docs/architecture/architecture.md) | Target architecture, data model, diagrams and open supervisor confirmations |
| [Architecture decisions](docs/adr/ADR-001-modular-monolith.md) | Modular monolith; linked storage and REST decisions |
| [OpenAPI](api/openapi.yaml) / [API guide](docs/api/api.md) | Full MVP design contract and examples; implementation status is explicit |
| [Traceability](docs/requirements/traceability.md) | Requirements, components, operations and planned acceptance evidence |
| [Test strategy and baseline](docs/quality/test-strategy.md) | Test layers, commands, measured coverage and remaining evidence |
| [CD and rollback plan](deploy/cd-plan.md) | Planned test deployment, immutable images and recovery |

## Checkpoints

| Checkpoint | Git Tag | Commit SHA | Status |
|---|---|---|---|
| CP1 — Problem and Requirements | `cp1` | 28dd973533e10420ae1407c3bf4f5642084d42e4 | Completed |
| CP2 — Architecture and Skeleton | TBD | TBD | In progress: steps 0–2; acceptance pending |
| CP3 — MVP and Quality | TBD | TBD | Planned |
| CP4 — Release Candidate | TBD | TBD | Planned |

### CP1 — Problem and Requirements

**Deliverables:** Product Brief, User Story Map, User Stories, Non-Functional Requirements, and Product Backlog.

**Changes:** Initial project definition, MVP scope, business and functional requirements, quality targets, and validation plan.

**Evidence:** Linked documentation and documented discovery evidence. Implementation and CI/CD verification are not required at this checkpoint.

**Status:** Completed

## Run the CP2 service

Prerequisites: Docker Engine/Desktop with Compose v2 (service completion conditions and bind
`create_host_path` support), and Python 3.12 for local credential preparation. The images are
Python 3.12.12 and PostgreSQL 17.7; Python dependencies are pinned in `pyproject.toml` and `uv.lock`.
The teaching resource target is 2 vCPU / 4 GiB combined; it has not been load-tested.

Create a local `.env` using `.env.example` and replace its password placeholder with a generated
URL-safe value. For a new checkout, this command creates it without overwriting an existing file:

```powershell
python -c "import secrets; from pathlib import Path; p=Path('.env'); p.open('x').write('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n')"
docker compose up --build -d
```

Compose waits for PostgreSQL, applies `alembic upgrade head` in a one-off migration container,
then starts the API at `http://127.0.0.1:8000`. PostgreSQL has no published host port. Data persists
in the `postgres_data` named volume. A failed migration prevents API startup; `/ready` also checks
connectivity and the applied Alembic revision. No `create_all` startup shortcut is used.

Prepare and provision demo data explicitly:

```powershell
python src/meterly/demo_keys.py
docker compose run --rm seed
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Expected bodies are `{"status":"ok"}` and `{"status":"ready"}`. Swagger is at `/docs` and shows
all four implemented operations: health, readiness, recordEvent and getUsage. Seed creates two workspaces, each with `c1/requests`
(unit `request`), plus `a_only/a_jobs` or `b_only/b_jobs` for isolation checks. Running it again
preserves keys and data. Different credentials for an existing demo workspace are rejected;
seed does not rotate credentials or create events/quotas. The API runs as a non-root container
user. The one-off seed runs as root solely to read the read-only, host-owned credentials file.

Raw high-entropy keys stay in ignored `.local/demo-keys.json`; only SHA-256 digests enter the DB.
Do not delete that file if reusing the demo database. To select A's key locally without printing it:

```powershell
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
```

Stop with `docker compose down` (retains the volume). Inspect `docker compose ps` and
`docker compose logs migrate api` for startup failures. API logs contain a generated request ID,
route template, status and duration, without query strings, raw keys, bodies or entity IDs.
Use `--no-access-log` when running Uvicorn outside Compose for the same logging policy.

## Local development and checks

Use uv 0.9.13 and CPython 3.12.12. The Windows MSYS2/MinGW Python distribution cannot use standard
CPython binary wheels; use a regular CPython installation or uv-managed Python.

```powershell
uv python install 3.12.12
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest
```

Without `METERLY_TEST_DATABASE_URL`, PostgreSQL tests explicitly skip; that is not database
verification. For the complete foundation checks, use a separate disposable PostgreSQL 17 DB:

```powershell
$env:METERLY_TEST_DB_PASSWORD = python -c "import secrets; print(secrets.token_hex(32))"
docker run --detach --rm --name meterly-test-db --publish 127.0.0.1:55432:5432 --env POSTGRES_DB=meterly_test --env POSTGRES_USER=meterly_test --env POSTGRES_PASSWORD=$env:METERLY_TEST_DB_PASSWORD postgres:17.7-bookworm
docker exec meterly-test-db pg_isready -U meterly_test -d meterly_test
# Run tests once pg_isready reports accepting connections.
$env:METERLY_TEST_DATABASE_URL = "postgresql+psycopg://meterly_test:$($env:METERLY_TEST_DB_PASSWORD)@127.0.0.1:55432/meterly_test"
uv run pytest
docker stop meterly-test-db
```

Each database test creates and removes its own randomly named schema. The test role needs CREATE
on that disposable database; developer tables are not truncated or dropped. Never point this
variable at a production database.

For native API development, set `DATABASE_URL` to an accessible PostgreSQL database using the
`postgresql+psycopg://` scheme, run `uv run alembic upgrade head`, then
`uv run uvicorn meterly.main:create_app --factory --no-access-log`. Readiness does not apply
migrations itself. `uv run meterly-seed` provisions the selected DB using the local key file.

## Current status and remaining CP2 work

Work branch: `feat/cp2-foundation`. [PR #1](https://github.com/domozhakova-valentina/Meterly/pull/1)
was closed at the owner's request. No new PR is requested. `main` and `cp1` are unchanged.

CP1 is preserved at its original tag and SHA. Step 0 reconciles the supplied design with current
requirements and records pending supervisor decisions in architecture section 8. Step 1 adds the
backend foundation, strict request validation, authentication dependency, structured errors/logs,
models/migration, repeatable provisioning and Compose configuration. It does not complete a
business story or the full CP2 checkpoint.

Step 2 implements `POST /v1/events` (201 new / 200 replay / 409 conflict) and `GET /v1/usage`
with an exact integer total and complete, ordered monthly breakdown. Both are workspace-scoped.
Accepted IDs can be replayed after month end; new events use the current UTC month and a
60-second maximum future skew without crossing a month boundary. Success follows commit.

After provisioning, select A's key using the command above and run:

```powershell
python scripts/smoke_api.py
```

The default collection has passed against native Uvicorn and PostgreSQL. `--full` requires CP3
quota endpoints. Public registry/quota endpoints remain CP3. Full acceptance/NFR workloads,
hosted CI validation, fresh-image network verification and submission remain open.
Supervisor confirmations, a green CI run and
the immutable `cp2` tag are not claimed.

Steps 3–4 now include unit/PostgreSQL/OpenAPI tests, coverage artifacts, an isolated Compose
verification script, a GitHub Actions workflow and a CD/rollback plan. Run the additional checks:

```powershell
uv run pytest --junitxml=reports/junit.xml --cov=meterly --cov-report=json:reports/coverage.json --cov-report=html:reports/htmlcov
docker build -t meterly:quality .
uv run python scripts/check_stack.py --image meterly:quality
```

Set METERLY_TEST_DATABASE_URL as described above. The stack checker needs Compose >=2.24.4 and
creates a disposable project on port 18001, leaving your existing application and volume intact.
[CI workflow](.github/workflows/ci.yml) runs on push, pull_request and manual dispatch; failures
are blocking and evidence is uploaded. Full submitted-SHA CI verification and its deliberate
negative run remain pending until executed. See the test strategy for actual local results.

No cp2 tag or acceptance is claimed while CI/submission and supervisor confirmations remain open.
Actual checks and review status are recorded in traceability; full NFR rows stay PLAN until their
complete evidence exists. Public registry/quota functionality remains CP3.
