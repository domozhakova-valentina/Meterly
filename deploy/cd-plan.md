# Deploy Meterly to the test stack

Owner: Valentina Domozhakova. Version: CP3. Status: verified on `meterly-test`.

## How delivery works

1. On a push to `main`, [GitHub Actions](../.github/workflows/ci.yml) builds, tests and scans the API image. After the checks pass, it publishes that image to GHCR. The job summary and `published-image.txt` in the quality artifact record the digest.
2. The private [Meterly-deploy repository](https://github.com/domozhakova-valentina/Meterly-deploy) runs the deployment on the Windows workstation that hosts Docker Desktop. The operator starts the job and selects the published digest. The job pulls the image and checks out the Compose files and smoke script from the revision recorded on the image.
3. The job uses the existing `meterly-test` Compose project. It checks PostgreSQL, runs migrations, starts the API, checks `/ready`, seeds demo records and runs the full smoke test. It records the previous image, the selected and running images, the source revision, status and timestamps. See the [verified run](../README.md#cp3-delivery-evidence).

The `meterly-deploy` runner label selects the Windows workstation. Local `.env` and `.local/demo-keys.json` supply the test configuration. Setup and access instructions are in the [deployment repository README](https://github.com/domozhakova-valentina/Meterly-deploy#readme).

## Deployment procedure

1. Start Docker Desktop and the registered runner with `run.cmd` in its installation folder. Wait for `Listening for Jobs`.
2. Copy the full `ghcr.io/…@sha256:…` reference from the successful Meterly CI run on `main`.
3. Open [Deploy Meterly test](https://github.com/domozhakova-valentina/Meterly-deploy/actions/workflows/deploy.yml), select **Run workflow** on `main` and enter the reference.
4. Open the summary and check for `SUCCESS`, matching requested and running images, `Readiness: passed` and `Full smoke: passed`. Download `deployment.txt` from that run's artifact for the delivery record.

The test API listens at `http://127.0.0.1:8000` on the runner. Keep its existing database volume and demo keys when updating it. Use a registry account with pull access if the image is private. The release override is [compose.release.yaml](compose.release.yaml).

## Rollback and recovery

The rehearsal is planned for CP4. For compatible migrations, use the previous image digest from the deployment report as a new deploy input. Check readiness and smoke, then confirm that the existing usage and limits are still present.

For an incompatible change, stop writes, restore the pre-change backup into a separate volume and check counts and checksums before switching. Record the time covered by any lost writes. The proposed recovery target is a successful daily backup outside the database volume, at most 24 hours of data loss, and a restore in 10 minutes with every record from the backup present. See [NFR-004](../docs/requirements/nfr.md#requirements-register).

## Failure diagnosis

- If `/health` returns `200` and `/ready` returns `503`, check `docker compose -p meterly-test ps -a` and `docker compose -p meterly-test logs db migrate api`. Check database health and the migration result before retrying the job.
- If a request fails, find its `X-Request-ID` in the API logs and compare the status and operation with the [API guide](../docs/api/api.md#4-errors-and-retry-policy). For an uncertain event write, retry with the same event ID and payload.
