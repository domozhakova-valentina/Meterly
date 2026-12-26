# Meterly test strategy

Valentina Domozhakova · CP4 · [Results](report.md) · [Tests by requirement](../requirements/traceability.md)

## Local tests

Run the commands from the repository root in PowerShell with Docker, Python 3.12.12 and uv 0.9.13. Keep port 55432 free for the test database. The unit tests cover input validation and time rules. Integration tests use a separate PostgreSQL schema for each case. They check the API contract, workspace access, retries, usage and quotas.

```powershell
uv python install 3.12.12
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy

$env:METERLY_TEST_DB_PASSWORD = python -c "import secrets; print(secrets.token_hex(32))"
docker run --detach --rm --name meterly-test-db --publish 127.0.0.1:55432:5432 --env POSTGRES_DB=meterly_test --env POSTGRES_USER=meterly_test --env POSTGRES_PASSWORD=$env:METERLY_TEST_DB_PASSWORD postgres:17.7-bookworm
docker exec meterly-test-db pg_isready -h 127.0.0.1 -U meterly_test -d meterly_test
```

Repeat the last command until PostgreSQL reports `accepting connections`. Then run the tests and stop the temporary database.

```powershell
$env:METERLY_TEST_DATABASE_URL = "postgresql+psycopg://meterly_test:$($env:METERLY_TEST_DB_PASSWORD)@127.0.0.1:55432/meterly_test"
uv run pytest --junitxml=reports/junit.xml --cov=meterly --cov-report=xml:reports/coverage.xml --cov-report=json:reports/coverage.json
uv run python scripts/check_coverage.py reports/coverage.json
docker stop meterly-test-db
Remove-Item Env:METERLY_TEST_DATABASE_URL, Env:METERLY_TEST_DB_PASSWORD
```

The JUnit and coverage reports are in `reports/`.

## Container checks

Build the local image and run the isolated checks on port 18001. The script tests migrations, repeated seeding, both smoke scenarios, persistence after restart and a database outage.

```powershell
docker build -t meterly:quality .
python scripts/check_stack.py --image meterly:quality
```

## Load and recovery

The [load test](load-test.md) measures latency and resource use. The following command repeats the retry, access, logging and recovery checks with the [image from 22 December](evidence/performance/image.txt).

```powershell
$image = (Get-Content 'docs/quality/evidence/performance/image.txt' -Raw).Trim()
python scripts/cp4_checks.py --image $image
```

The script uses port 18021 and removes its temporary containers and volume. It saves the reports and backup in `.local/meterly-cp4-…`.

## CI checks

The [workflow](../../.github/workflows/quality.yml) runs the tests and checks the [coverage targets](../requirements/nfr.md#targets). It validates OpenAPI and builds the Python package and Docker image. Bandit checks the Python code, Trivy scans dependencies and the image, and Gitleaks checks Git history.

The `quality-<SHA>` artifact contains JUnit, coverage, scan results and build logs. A successful push to `main` publishes the checked image.
