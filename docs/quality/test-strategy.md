# Meterly test strategy and CP2 baseline

Owner: Valentina Domozhakova. Version: CP2, 2026-12-01.
Status: local checks executed; hosted CI acceptance and supervisor review pending.

## Layers and isolation

| Layer | Implementation | Requirements |
|---|---|---|
| Unit | `test_time_rules.py`, strict schema tests in `test_foundation.py` | US-002/003; NFR-005 |
| PostgreSQL/API | `test_metering.py`, `test_quality.py`, `test_postgres_foundation.py` | US-001 prerequisites, US-002–004; NFR-002–006 |
| Contract | `test_contract_success_replay_and_all_documented_event_errors`: validates real responses against `api/openapi.yaml` with JSON Schema, including status and request ID | NFR-005; implemented CP2 operations |
| Failure | Database dependency failure, lost commit acknowledgment, missing credentials, foreign-only IDs | NFR-003/005 |
| Container E2E | `scripts/check_stack.py`: migrations, two seed runs, existing smoke collection, restart persistence, DB outage | NFR-004/006 |
| Static/build/secrets | Ruff, strict Mypy, locked installation, wheel and image builds, Gitleaks | NFR-008 |

Use a disposable PostgreSQL 17 database. `METERLY_TEST_DATABASE_URL` is required for integration
tests; without it those tests skip and the result is not complete verification. CI always supplies
it. Each test owns a random schema and removes only that schema. Credentials are generated per
fixture; domain tables in developer databases are never truncated. The container E2E uses a
random Compose project, generated credentials and its own volume; cleanup runs in `finally`.
It requires Compose >=2.24.4 for the `!override` merge tag and a free localhost port (default 18001).

## Commands and retained artifacts

```powershell
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest --junitxml=reports/junit.xml --cov=meterly --cov-report=xml:reports/coverage.xml --cov-report=json:reports/coverage.json --cov-report=html:reports/htmlcov
docker build -t meterly:quality .
uv run python scripts/check_stack.py --image meterly:quality
```

Set the test DB URL privately before pytest. Windows environments with conflicting pytest temp
permissions can add `--basetemp=tmp/quality-pytest-run -o cache_dir=tmp/quality-pytest-cache`.
`reports/` is ignored locally. CI uploads JUnit, coverage JSON/XML/HTML, package artifacts and a
redacted secret-scan report as `quality-<SHA>` even when earlier steps fail. Build logs remain in
the CI run. No application modules are excluded from coverage; branch measurement is enabled.

## Measured baseline

Executed 2026-12-01 with CPython 3.12.12 on Windows, PostgreSQL 17.7 in the separate
`meterly-quality-db` Docker container. Application/test/config source commit:
`3259fc8fad480c445619339a2543a76a39df006d` (application behavior retained from `40f9770`).
The submission tag and successful hosted run remain pending; no green run is invented.

| Metric | Actual |
|---|---|
| Tests | 60 passed, zero skipped |
| Own application line coverage | 463/504 = 91.87% |
| Own application branch coverage | 63/78 = 80.77% |
| Combined coverage.py measure | 90.38% |
| Application services line coverage | 62/64 = 96.88% |
| Application services branch coverage | 15/16 = 93.75% |

Local evidence: `reports/junit.xml`, `reports/coverage.json`, `reports/coverage.xml`,
`reports/htmlcov/index.html`. One dependency warning remains about Starlette's deprecated httpx
TestClient adapter. Container E2E passed against the existing `meterly:local` image: startup,
repeatable provisioning, HTTP smoke, restart preservation and outage checks. Rebuilding with
the updated lock reached dependency installation but timed out downloading pydantic-core even
with 180 seconds; fresh image build verification remains pending until network/CI succeeds.

The CP3 line-coverage targets (70% application, 80% business logic) are not lowered; this CP2
pipeline records a baseline rather than claiming full MVP acceptance. Current services contain
metering and readiness; quota business logic is not implemented yet.

## Remaining evidence

PERF-01/RES-01 require the agreed resource budget and full CP3 quota mix. REL-01 still needs the
1,000-retry/100-pair workload. SEC-01 needs the complete public registry/quota access matrix.
DATA-01 needs backup freshness and timed restore, beyond restart persistence. OBS-01 needs the
full 100-request log sample. Run hosted CI, including a deliberately failing temporary branch,
before submission; local success does not establish that GitHub executed the workflow.
Supervisor confirmations are retained in architecture section 8. No release tag is created here.
