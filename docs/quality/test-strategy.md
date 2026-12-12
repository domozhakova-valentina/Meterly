# Meterly test strategy

Owner: Valentina Domozhakova. Version: CP3.
Status: See the [quality report](report.md) for hosted results and outstanding checks.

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
tests. CI supplies it. Each database test creates and removes its own schema. The Compose test
uses a separate project, generated credentials and its own volume. It cleans up its resources
when it finishes.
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

## CP2 baseline

The 1 December 2026 run used Python 3.12.12 and PostgreSQL 17.7 on Windows. That run covered
the first ingestion and reporting flow. The [original measurements](cp2-results.json) and
[sanitized JUnit report](cp2-junit.xml) are kept as historical evidence.
