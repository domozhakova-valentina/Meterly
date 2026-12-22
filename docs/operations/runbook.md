# Meterly runbook

Owner: Valentina Domozhakova. Version: CP4.

## Environment and configuration

The test service runs on a Windows self-hosted GitHub Actions runner with Docker Desktop. Compose runs one API container, PostgreSQL 17.7 and one-time migration and seed commands. The API is available at `http://127.0.0.1:8000`. PostgreSQL is only available on the Compose network. The persistent data volume belongs to the `meterly-test` project.

| Setting | Location / use |
|---|---|
| API image | Full immutable GHCR digest from the successful CI run |
| PostgreSQL | `postgres:17.7-bookworm` |
| API runtime | Python 3.12.16, Alpine 3.25 |
| Database password and URL | Local `.env`, supplied to Compose. `DATABASE_URL` is assembled from it. |
| Demo API keys | Local `.local/demo-keys.json`, provisioned by seed. PostgreSQL stores the SHA-256 digests. |
| Deployment runner | Private Meterly-deploy repository, label `meterly-deploy` |
| Test limits | 2 vCPU/4 GiB for the API and database during the isolated benchmark. See [load test conditions](../quality/load-test.md). |

The service accepts local HTTP. Exposing it on an external network requires TLS. Keep local credentials and backups outside the public repository.

## Start, deploy and stop

For an independent local setup, follow the [README](../../README.md#run-locally).

CI on `main` runs tests and security checks before publishing the image to GHCR. The deployment job selects that same image by digest, starts PostgreSQL, runs migrations, checks readiness and runs the full HTTP smoke test.

1. Start Docker Desktop and run `run.cmd` in the registered runner's installation folder. Wait for `Listening for Jobs`.
2. Open the successful [Meterly CI run](https://github.com/domozhakova-valentina/Meterly/actions) and copy the full image digest from the summary or `published-image.txt`.
3. Open [Deploy Meterly test](https://github.com/domozhakova-valentina/Meterly-deploy/actions/workflows/deploy.yml), select **Run workflow** on `main` and enter the image reference.
4. Confirm `SUCCESS`, matching requested and running images, `Readiness: passed` and `Full smoke: passed`. Save the run link and its `deployment.txt` artifact.

To find the test containers from PowerShell on the runner:

```powershell
$project = 'meterly-test'
$api = docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=api'
$db = docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=db'
docker inspect --format '{{.Config.Image}}' $api
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Both endpoints should be healthy. For the smoke check, run `scripts/smoke_api.py --full` with the configured test workspace key as described in the README.

To stop the test API and database without deleting the volume:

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

To summarize requests, failures and duration for the last ten minutes:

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

The 100-request observation check and load measurements are in the [quality report](../quality/report.md). Logs and resource samples are sufficient for this local service.

## Troubleshooting

| Problem | Diagnosis | Action |
|---|---|---|
| Database unavailable | `/health` may return 200 while `/ready` and usage requests return 503. Run `docker logs --tail 100 $db` and `docker exec $db pg_isready -U meterly -d meterly`. | Restore database availability. Retry readiness and smoke. |
| A request fails | Read the response HTTP status and request ID. Find that ID in `docker logs --since 10m $api`. | Correct 4xx input or credentials. For 503/uncertain writes, retry the same event ID and payload. |
| Migration fails | Inspect `docker ps -a` and logs of the migration container. Read the current Alembic revision with the SQL command below. | Check compatibility and the backup before changing the schema. Keep the existing data volume. |

```powershell
docker exec $db psql -U meterly -d meterly -At -c 'SELECT version_num FROM alembic_version;'
```

## Backup and restore

Take a logical backup outside the database volume once a day and before migrations. With daily successful backups, the target recovery point is at most 24 hours of lost writes. Restore time target is ten minutes.

Pause application writes before making a backup for a migration or rollback so the saved snapshot and the comparison describe the same state. Keep a private copy of the corresponding configuration and workspace keys.

```powershell
$backupDir = (New-Item -ItemType Directory -Force '.local/backups').FullName
$backup = Join-Path $backupDir ("meterly-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump')
docker exec $db pg_dump -U meterly -d meterly -Fc -f /tmp/meterly-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed' }
docker cp "${db}:/tmp/meterly-backup.dump" $backup
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed' }
Get-Item $backup
```

Restore into a fresh database container with no host port. This procedure creates a new empty database and a separate volume.

```powershell
$restore = 'meterly-restore-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$restorePassword = [guid]::NewGuid().ToString('N')
docker run -d --rm --name $restore -e "POSTGRES_PASSWORD=$restorePassword" `
    -e POSTGRES_USER=meterly -e POSTGRES_DB=meterly postgres:17.7-bookworm
docker exec $restore pg_isready -h 127.0.0.1 -U meterly -d meterly
# Repeat pg_isready until it reports accepting connections.
docker cp $backup "${restore}:/tmp/meterly-backup.dump"
docker exec $restore pg_restore -U meterly -d meterly --exit-on-error /tmp/meterly-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'Restore failed' }
```

Compare the same five tables in the source and restored databases. Use this count and checksum query once per table, with writes still paused.

```powershell
foreach ($table in 'workspaces','customers','meters','quotas','usage_events') {
    $sql = "SELECT count(*), md5(COALESCE(string_agg(to_jsonb(t)::text, E'\n' ORDER BY to_jsonb(t)::text), '')) FROM $table AS t;"
    docker exec $db psql -U meterly -d meterly -At -c $sql
    docker exec $restore psql -U meterly -d meterly -At -c $sql
}
```

The two lines for each table must match. In a rehearsal, remove the temporary restore container after verification with `docker stop $restore`. During an actual recovery, only switch the service to the verified restored database after confirming the image and schema are compatible. Keep the original backup and volume until readiness and smoke pass.

The [CP4 recovery result](../quality/evidence/operations/data-01.json) confirms matching counts and checksums and a restore time of 2.782 seconds. The [recovery check script](../../scripts/cp4_checks.py) performs the same procedure on disposable databases.

## Rollback

1. Record the running image, database revision and usage/quota values for a known test customer. Save a backup.
2. If the new deploy fails or a regression is found, record its failed status. Read the previous image digest from the deployment report.
3. Verify the previous image supports the current database schema. The tested CP3 build uses migration `0001_initial`. For compatible schemas, select the previous digest in the deployment workflow.
4. Check the running digest, readiness, full smoke and the saved customer's usage and quota. Save the rollback run artifact. Deploy the selected candidate again and repeat the checks.
5. For incompatible schemas, recover the pre-change snapshot into a fresh volume using the restore procedure. Record the time range of writes lost after that snapshot before putting the service back into use.

The release status and available deployment evidence are in the [quality report](../quality/report.md#release-acceptance-status).
