# Meterly runbook

Valentina Domozhakova · CP4 · [Test deployment](../../README.md#delivery-record)

## Environment and configuration

The Windows runner for `Meterly-deploy` uses Docker Desktop. The `meterly-test` project exposes the API at `http://127.0.0.1:8000`. PostgreSQL runs inside the Compose network and stores data in a named volume.

| Setting | Location / use |
|---|---|
| API image | Full image reference from the successful CI run |
| PostgreSQL | `postgres:17.7-bookworm` |
| API runtime | Python 3.12.16, Alpine 3.25 |
| Database password and URL | Compose builds `DATABASE_URL` from `POSTGRES_PASSWORD` in the local `.env` file. |
| Demo API keys | Local `.local/demo-keys.json`, provisioned by seed. PostgreSQL stores the SHA-256 digests. |
| Deployment runner | Private Meterly-deploy repository, label `meterly-deploy` |
| Test limits | 2 vCPU/4 GiB for the API and database during the isolated benchmark. See [load test conditions](../quality/load-test.md). |

Keep credentials and backups outside Git. Use TLS for any external access.

## Start, deploy and stop

For a local development copy, follow the [README](../../README.md#run-locally).

CI on `main` publishes the image to GitHub Container Registry after the tests and security scans pass.

1. Start Docker Desktop and run `run.cmd` in the registered runner's installation folder. Wait for `Listening for Jobs`.
2. Open the successful [Meterly CI run](https://github.com/domozhakova-valentina/Meterly/actions) and copy the full image reference from `Published image` in the summary or from `published-image.txt`.
3. Open [Deploy Meterly test](https://github.com/domozhakova-valentina/Meterly-deploy/actions/workflows/deploy.yml), select **Run workflow** on `main` and enter the image reference.
4. Check that `Requested image` and `Running image` match. Both `Readiness` and `Full smoke` should show `passed`. Save the run link and `deployment.txt`.

Run these commands in PowerShell on the runner to find the containers and check the image.

```powershell
$project = 'meterly-test'
$api = docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=api'
$db = docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=db'
docker inspect --format '{{.Config.Image}}' $api
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Expect `ok` from `/health` and `ready` from `/ready`. To repeat the smoke test, set `METERLY_API_KEY` to the test workspace key and run `python scripts/smoke_api.py --full` from the Meterly repository.

Stop both containers and keep the volume.

```powershell
docker stop $api $db
```

Start them again by running the deployment workflow with the same image digest.

## Logs and resource use

Each API response carries an `X-Request-ID`. The API writes JSON logs with the request ID, operation, method, HTTP status and duration in milliseconds. Keys and request bodies are excluded.

```powershell
docker logs --since 10m $api 2>&1
docker stats --no-stream $api $db
```

Count requests by status and check the average and longest response times over the last ten minutes.

```powershell
$rows = @(docker logs --since 10m $api 2>&1 | ForEach-Object {
    $line = $_.ToString()
    if ($line.StartsWith('{')) {
        $row = ConvertFrom-Json -InputObject $line
        if ($row.event -eq 'http_request') { $row }
    }
})
$rows.Count
$rows | Group-Object status | Select-Object Name, Count
$rows | Measure-Object -Property duration_ms -Average -Maximum
```

## Troubleshooting

| Problem | Diagnosis | Action |
|---|---|---|
| Database unavailable | `/health` may return 200 while `/ready` and usage requests return 503. Run `docker logs --tail 100 $db` and `docker exec $db pg_isready -U meterly -d meterly`. | Start the database if it stopped. Check `/ready` and repeat the smoke test. |
| A request fails | Read the response HTTP status and request ID. Find that ID in `docker logs --since 10m $api`. | Correct 4xx input or credentials. After a 503 or a timeout, retry the event with the same ID and payload. |
| Migration fails | Inspect `docker ps -a` and logs of the migration container. Check the Alembic revision with the command below. | Check compatibility and the backup before changing the schema. Keep the existing data volume. |

```powershell
docker exec $db psql -U meterly -d meterly -At -c 'SELECT version_num FROM alembic_version;'
```

## Backup and restore

Save a database dump outside the volume each day and before migrations. The recovery targets are at most 24 hours of lost writes and ten minutes to restore the data.

For a migration or rollback, pause writes before taking the backup. Keep the matching configuration and workspace keys in a private location.

```powershell
$backupDir = (New-Item -ItemType Directory -Force '.local/backups').FullName
$backup = Join-Path $backupDir ("meterly-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump')
docker exec $db pg_dump -U meterly -d meterly -Fc -f /tmp/meterly-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed' }
docker cp "${db}:/tmp/meterly-backup.dump" $backup
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed' }
Get-Item $backup
```

Start a temporary PostgreSQL container for the restore.

```powershell
$restore = 'meterly-restore-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$restorePassword = [guid]::NewGuid().ToString('N')
docker run -d --rm --name $restore -e "POSTGRES_PASSWORD=$restorePassword" `
    -e POSTGRES_USER=meterly -e POSTGRES_DB=meterly postgres:17.7-bookworm
docker exec $restore pg_isready -h 127.0.0.1 -U meterly -d meterly
```

Repeat `pg_isready` until it reports `accepting connections`. Then copy and restore the dump.

```powershell
docker cp $backup "${restore}:/tmp/meterly-backup.dump"
if ($LASTEXITCODE -ne 0) { throw 'Restore copy failed' }
docker exec $restore pg_restore -U meterly -d meterly --exit-on-error /tmp/meterly-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'Restore failed' }
```

With writes paused, compare row counts and checksums for all five tables.

```powershell
foreach ($table in 'workspaces','customers','meters','quotas','usage_events') {
    $sql = "SELECT count(*), md5(COALESCE(string_agg(to_jsonb(t)::text, E'\n' ORDER BY to_jsonb(t)::text), '')) FROM $table AS t;"
    docker exec $db psql -U meterly -d meterly -At -c $sql
    docker exec $restore psql -U meterly -d meterly -At -c $sql
}
```

The two lines for each table must match. After a test restore, run `docker stop $restore`. For a real recovery, check that the application supports the restored schema before switching databases. Keep the original backup and volume until readiness and smoke pass.

The [recovery script](../../scripts/cp4_checks.py) runs this check on disposable databases.

## Rollback

1. Record the running image, database revision and the usage and quota for a test customer. Save a backup.
2. If the new version fails a check, save the deployment report and copy the previous image reference.
3. Compare the database revision with the migrations in the previous image. Both tested candidates use revision `0001`. If the schema is compatible, run the deployment workflow with the previous image reference.
4. Check the running digest, readiness, full smoke and the saved customer's usage and quota. Save the rollback run artifact. Deploy the selected candidate again and repeat the checks.
5. If the schemas differ, restore the pre-change snapshot into a fresh database first. Record which writes occurred after the snapshot and would be lost.

The [rollback protocol](../acceptance/psi.md#rollback-baseline) shows the two image changes and the quota responses.
