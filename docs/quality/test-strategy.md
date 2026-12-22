# Meterly test strategy

Owner: Valentina Domozhakova. Version: CP4.

| Layer | Checks |
|---|---|
| Unit | Schema validation, quantity and UTC time rules |
| PostgreSQL/API | Registry, exact usage, deduplication, concurrent writes, quotas and tenant isolation |
| Contract | OpenAPI validation, runtime routes, response formats and authentication |
| Failure | Rejected inputs, unavailable database and uncertain commit responses |
| Container | Migrations, repeated seed, HTTP smoke, restart and database outage |
| CP4 | Load, resource use, 1,000 retries, 100 concurrent pairs, access matrix, logs, backup and restore |

The [traceability matrix](../requirements/traceability.md) identifies the individual tests.

## Automated tests

Use Python 3.12.12, uv 0.9.13 and a disposable PostgreSQL 17 database.

```powershell
uv python install 3.12.12
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy

$env:METERLY_TEST_DB_PASSWORD = python -c "import secrets; print(secrets.token_hex(32))"
docker run --detach --rm --name meterly-test-db --publish 127.0.0.1:55432:5432 --env POSTGRES_DB=meterly_test --env POSTGRES_USER=meterly_test --env POSTGRES_PASSWORD=$env:METERLY_TEST_DB_PASSWORD postgres:17.7-bookworm
docker exec meterly-test-db pg_isready -U meterly_test -d meterly_test
# Continue once pg_isready reports accepting connections.
$env:METERLY_TEST_DATABASE_URL = "postgresql+psycopg://meterly_test:$($env:METERLY_TEST_DB_PASSWORD)@127.0.0.1:55432/meterly_test"
uv run pytest --junitxml=reports/junit.xml --cov=meterly --cov-report=xml:reports/coverage.xml --cov-report=json:reports/coverage.json
uv run python scripts/check_coverage.py reports/coverage.json
docker stop meterly-test-db
Remove-Item Env:METERLY_TEST_DATABASE_URL, Env:METERLY_TEST_DB_PASSWORD
```

Each PostgreSQL test uses its own schema. The integration suite requires the test database URL. CI also validates OpenAPI and builds the Python package and Docker image.

For the isolated container checks:

```powershell
docker build -t meterly:quality .
python scripts/check_stack.py --image meterly:quality
```

For CP4, follow the [load test](load-test.md). Use the published image digest for the other checks.

```powershell
$image = (Get-Content 'docs/quality/evidence/performance/image.txt' -Raw).Trim()
python scripts/cp4_checks.py --image $image
```

The CP4 script uses a separate Compose project (port 18021 by default) and removes its test containers and volume after completion. The reports and backup are written to a new ignored `.local/meterly-cp4-...` directory.

## Quality gates

The [CI workflow](../../.github/workflows/quality.yml) enforces formatting, lint, types, all tests, application line coverage of at least 70%, business logic coverage of at least 80%, contract validation and builds. Bandit checks Python code, Trivy checks dependencies and the image, and Gitleaks checks Git history. High and critical findings require resolution or an approved exception.

CI retains JUnit, coverage files, scanner outputs and build logs as `quality-<SHA>`. See the [quality report](report.md) for the actual results.
