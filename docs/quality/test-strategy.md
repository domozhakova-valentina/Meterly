# Meterly test strategy and coverage baseline

Owner: Valentina Domozhakova. Version: CP3 in progress.
Status: CP3 workflow defined. The measured CP2 baseline is retained below.

## Layers and isolation

| Layer | Implementation | Requirements |
|---|---|---|
| Unit | `test_time_rules.py`, strict schema tests in `test_foundation.py` | US-002/003; NFR-005 |
| PostgreSQL/API | `test_metering.py`, `test_quality.py`, `test_quotas.py`, `test_postgres_foundation.py` | US-001–006 and NFR-002–006 |
| Contract | OpenAPI Spec Validator checks `api/openapi.yaml`. Pytest compares runtime routes, methods, operation IDs, response codes and authentication with the contract and validates actual response bodies and request IDs. | NFR-005 and MVP operations |
| Failure | Database dependency failure, lost commit acknowledgment, missing credentials, foreign-only IDs | NFR-003/005 |
| Container E2E | `scripts/check_stack.py` runs migrations, seeds twice, exercises accounting and quotas over HTTP, and checks restart persistence and DB outage. | NFR-004/006 |
| Static/build/security | Ruff, strict Mypy, locked installation, wheel and image builds, Bandit, Trivy and Gitleaks | NFR-008 |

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
uv run python scripts/check_coverage.py reports/coverage.json
uvx openapi-spec-validator==0.9.0 api/openapi.yaml
docker build -t meterly:quality .
uv run python scripts/check_stack.py --image meterly:quality
```

Set the test DB URL privately before pytest. Windows environments with conflicting pytest temp
permissions can add `--basetemp=tmp/quality-pytest-run -o cache_dir=tmp/quality-pytest-cache`.
`reports/` is ignored locally. CI uploads the available reports as `quality-<SHA>` even when an
earlier step fails. If artifacts would expire before grading, attach a sanitized copy to the
checkpoint release.

## CP3 quality gates

- **Coverage.** At least 70% line coverage across `src/meterly` and 80% across the service modules
  in `src/meterly/services`. Each threshold uses the sum of covered and executable lines across
  its scope. Branch coverage is reported separately. CI retains JUnit, coverage JSON/XML/HTML and
  the result of the threshold checks in `coverage-gates.txt`.
- **Security.** Bandit scans the application's Python code, migrations and scripts. Trivy audits
  Python dependencies from `uv.lock`, including development dependencies, and scans the built
  Meterly image for vulnerable OS and application packages. A high Bandit finding or a high or
  critical Trivy finding fails CI. Gitleaks scans Git history and redacts findings in its JSON
  report. CI retains the three scan reports, the redacted Gitleaks report, OpenAPI validation and
  the image build log. [Trivy Python dependency support](https://www.trivy.dev/docs/latest/guide/coverage/language/python/)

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

These CP2 measurements predate the registry and quota implementations and the CP3 workflow gates.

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
