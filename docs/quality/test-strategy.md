# Meterly test strategy and CP2 baseline

Owner: Valentina Domozhakova. Version: CP2, 2026-12-01.
Status: local checks executed; hosted CI acceptance and supervisor review pending.

## Layers and isolation

| Layer | Implementation | Requirements |
|---|---|---|
| Unit | `test_time_rules.py`, strict schema tests in `test_foundation.py` | US-002/003; NFR-005 |
| PostgreSQL/API | `test_metering.py`, `test_quality.py`, `test_postgres_foundation.py` | US-001 prerequisites, US-002–004; NFR-002–006 |
| Contract | `test_event_and_usage_responses_match_contract`: validates real responses against `api/openapi.yaml` with JSON Schema, including status and request ID | NFR-005; implemented CP2 operations |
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
If CI artifacts would expire before grading, attach a sanitized copy to the checkpoint release.

## Measured baseline

Executed 2026-12-01 with CPython 3.12.12 on Windows, PostgreSQL 17.7 in the separate
`meterly-review-db` Docker container. Measured implementation/test revision:
`4151579d73a7a4531474b72a1e6af8cde31bdbef`.
The final submission key is recorded once in README. It may identify a later documentation-only
commit; no implementation change is covered by this baseline without rerunning the checks.

| Metric | Actual |
|---|---|
| Tests | 70 passed, zero skipped |
| Own application line coverage | 471/512 = 91.99% |
| Own application branch coverage | 65/80 = 81.25% |
| Combined coverage.py measure | 90.54% |
| Application services line coverage | 67/69 = 97.10% |
| Application services branch coverage | 17/18 = 94.44% |

Local evidence: `reports/review-junit.xml`, `reports/review-coverage.json`,
`reports/review-coverage.xml` and `reports/review-htmlcov/index.html`. One dependency warning
remains about Starlette's deprecated httpx TestClient adapter.

The package includes [baseline metrics](cp2-results.json) and [sanitized JUnit results](cp2-junit.xml)
so the recorded measurements remain available without the author's ignored local files.
The JUnit copy contains test names, timings and statuses; machine names and captured logs are omitted.

A source-only copy (without `.env`, demo keys, tool caches or virtual environments) built with
the normal Dockerfile as `meterly:review`. The isolated stack check passed on that image:
migrations, repeated seed, HTTP smoke, restart preservation and DB outage. This verifies local
reproducibility; the final tagged checkout and hosted run still need their own evidence.

Gitleaks 8.24.3 found no leaks in the current source snapshot or in 11 local Git commits
(`reports/review-gitleaks-history.json`). Temporary failing test/lint files produced nonzero exit
codes locally; this does not replace the hosted CI negative experiment.

The CP3 line-coverage targets (70% application, 80% business logic) are not lowered; this CP2
pipeline records a baseline rather than claiming full MVP acceptance. Current services contain
metering and readiness; quota business logic is not implemented yet.

## CP2 verification boundary

PERF-01/RES-01 require the agreed resource budget and full CP3 quota mix. REL-01 still needs the
1,000-retry/100-pair workload. SEC-01 needs the complete public registry/quota access matrix.
DATA-01 needs backup freshness and timed restore, beyond restart persistence. The local OBS-01
100-request sample passes. Local checks include the source-only Docker build and stack run.
Hosted CI and the deliberate failing-check experiment have not been executed for the work branch;
GitHub returned zero runs when checked on 2026-12-01. Supervisor confirmations are listed in
architecture section 8, and no release tag has been created. These are recorded readiness limits,
not blank report fields or claims of completed acceptance.

## CP2 demonstration

The complete 5/3/2-minute script and commands are in [CP2 defense scenario](../defense/cp2.md).
