# Load test (PERF-01 and RES-01)

Valentina Domozhakova · CP4 · [Results from 22 December](report.md#performance-and-resources)

## 1. Start a separate stack

Use PowerShell from the repository root. Start Docker Desktop and check that port 18010 is free. Use Python 3.12 and Docker Compose 2.24.4 or newer. Run the test within one UTC month. The [Compose override](../../scripts/quality/compose.load.yaml) limits each container to one CPU and gives the API 1 GiB of RAM and PostgreSQL 3 GiB.

The commands use the [CP3 image](evidence/performance/image.txt) from the recorded test. To test another build, replace the `$env:METERLY_IMAGE` assignment below with its full image reference.

```powershell
$project = 'meterly-perf-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$bench = (New-Item -ItemType Directory -Path ".local/$project" -Force).FullName
$envFile = Join-Path $bench 'bench.env'
$password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
Set-Content -LiteralPath $envFile -Value "POSTGRES_PASSWORD=$password" -Encoding ASCII
Remove-Variable password

$env:METERLY_IMAGE = (Get-Content 'docs/quality/evidence/performance/image.txt' -Raw).Trim()
$compose = @('-p', $project, '--env-file', $envFile,
             '-f', 'compose.yaml', '-f', 'deploy/compose.release.yaml',
             '-f', 'scripts/quality/compose.load.yaml')
docker compose @compose up -d --no-build --wait --wait-timeout 90
Invoke-RestMethod http://127.0.0.1:18010/ready
```

## 2. Insert test data

Run the [seed script](../../scripts/quality/seed.sql) once on the empty database. A second insert uses the same IDs and causes a duplicate key error.

```powershell
Get-Content 'scripts/quality/seed.sql' -Raw |
    docker compose @compose exec -T db psql -U meterly -d meterly -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) { throw 'Fixture setup failed' }

Invoke-RestMethod 'http://127.0.0.1:18010/v1/quotas/c1/m1/status' `
    -Headers @{'X-API-Key' = 'meterly-perf-only-key-1'}
```

Expect 100 workspaces, 1,000 customers, 200 meters, 2,000 quotas and 100,000 events. The quota check should show 50 used, a limit of 100 and 50 remaining. The key in this example belongs to the test dataset.

## 3. Run k6

```powershell
python scripts/quality/run_load.py --bench $bench
```

The [runner](../../scripts/quality/run_load.py) starts k6 in Docker. The [scenario](../../scripts/quality/load.js) warms up for two minutes and measures ten minutes at 10 requests per second. Check `results.json` in the new `$bench/results-…` directory for response times, errors and peak resource use. The [requirements](../requirements/nfr.md#targets) give the limits.

If the script stops while writing the report, rebuild it from the saved samples.

```powershell
$results = Get-ChildItem -LiteralPath $bench -Directory -Filter 'results-*' |
    Sort-Object Name -Descending | Select-Object -First 1
python scripts/quality/run_load.py --summarize $results.FullName
```

## 4. Stop the stack

```powershell
docker compose @compose down
Remove-Item Env:METERLY_IMAGE
```

Use a fresh project for each run. The previous run adds events to the database, so its counts will differ from the initial dataset.
