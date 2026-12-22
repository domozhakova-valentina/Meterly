# Load test (PERF-01 and RES-01)

Owner: Valentina Domozhakova. Version: CP4.

The API and PostgreSQL run in a dedicated Docker Compose project with 1 CPU and 1 GiB RAM for the API and 1 CPU and 3 GiB for the database. The workload uses 100 workspaces, 1,000 customers, 200 meters, 2,000 quotas and 100,000 events. Both phases run within the same UTC month.

## 1. Start an isolated stack

From the repository root in PowerShell, specify a published image by its digest. The following uses the [recorded image](evidence/performance/image.txt).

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

Port 18010 must be free. The [Compose override](../../scripts/quality/compose.load.yaml) applies the resource limits and uses port 18010.

## 2. Insert test data

```powershell
Get-Content 'scripts/quality/seed.sql' -Raw |
    docker compose @compose exec -T db psql -U meterly -d meterly -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) { throw 'Fixture setup failed' }

Invoke-RestMethod 'http://127.0.0.1:18010/v1/quotas/c1/m1/status' `
    -Headers @{'X-API-Key' = 'meterly-perf-only-key-1'}
```

Run the [seed script](../../scripts/quality/seed.sql) once per fresh database. Expect counts of 100, 1,000, 200, 2,000 and 100,000. The quota check returns usage 50, limit 100 and remaining 50. The fixture keys are synthetic and belong to the isolated performance stack.

## 3. Run k6

```powershell
python scripts/quality/run_load.py --bench $bench
```

The [runner](../../scripts/quality/run_load.py) pulls k6 and uses the same image digest for a two-minute warm-up and a ten-minute measurement. The [k6 scenario](../../scripts/quality/load.js) sends five event writes, three usage reads and two quota reads per second. Expected p95, HTTP 5xx and resource thresholds are in the [NFR register](../requirements/nfr.md). The runner reports Docker CPU and memory peaks from samples collected throughout the measurement.

Results are saved in `$bench/results-...`. If report generation is interrupted after k6 finishes, recover the summary without repeating the test.

```powershell
$results = Get-ChildItem -LiteralPath $bench -Directory -Filter 'results-*' |
    Sort-Object Name -Descending | Select-Object -First 1
python scripts/quality/run_load.py --summarize $results.FullName
```

The actual request count can differ by one iteration per scenario at the duration boundary. Check the measured rate, dropped iterations and HTTP outcomes. Keep the raw files, image references and summary.

Stop the performance stack when the measurement is complete.

```powershell
docker compose @compose down
```

The recorded run used Docker Desktop with a Linux engine. Results and environment details are in the [quality report](report.md#performance-and-resources), with the [raw metrics](evidence/performance/metrics.jsonl.gz) and [summary](evidence/performance/results.json).
