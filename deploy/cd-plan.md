# Meterly CD plan

Owner: Valentina Domozhakova. Version: CP2, 2026-12-01. Status: planned; automatic CD is CP3.

## Target and delivery

Use an isolated Compose project on a teaching VM or trusted runner, with 2 vCPU / 4 GiB as the
proposed API+DB budget. No paid cloud or public ingress is required. The owner is Valentina.
CI must pass on the exact source SHA, then publish the already checked image to an available
registry with an immutable SHA tag (prefer recording its digest). A deploy job with optional
manual approval receives credentials only on a trusted branch; untrusted PRs receive none.

The deploy record must include source SHA, image digest, timestamp, operator/job, migration head,
previous image reference, readiness/smoke results and rollback outcome. Publishing/deployment
credentials and remote backup storage are not yet configured.

## Deployment procedure

Provide POSTGRES_PASSWORD privately and METERLY_IMAGE as an immutable image reference.
Keep the named volume; do not run `down --volumes` against the teaching/developer environment.

```powershell
docker pull $env:METERLY_IMAGE
docker compose -p meterly-test -f compose.yaml -f deploy/compose.release.yaml up -d --no-build --wait
Invoke-RestMethod http://127.0.0.1:8000/ready
```

The migration container runs before the API. In a persistent environment, explicitly execute
`docker compose -p meterly-test -f compose.yaml -f deploy/compose.release.yaml run --rm migrate`
before `up`, so the new migration command is not accidentally skipped by an old completed
container. Deploy only backward-compatible migrations while an old API may still be running;
otherwise schedule maintenance. Failed migration/readiness/smoke marks the deployment failed.
Use separately provisioned demo credentials for smoke, never real customer production data.

New environments require key preparation and the explicit seed command described in README.
Existing environments retain their keys; deployment must not silently rotate credentials.
Use `scripts/check_stack.py --image <reference>` to exercise the image in a disposable stack
before deploying to the persistent teaching environment.

## Rollback and recovery

Retain the previous immutable image reference. For compatible migrations set METERLY_IMAGE to
that reference and rerun `up -d --no-build --wait`, then readiness and smoke. Do not automatically
run Alembic downgrade: it may destroy accepted events. If compatibility cannot be guaranteed,
stop writes, restore the pre-migration backup into a separate volume, verify counts/checksums,
then switch the environment and record the actual loss window. Never overwrite the only backup.

Proposed policy: daily logical backups outside the DB volume, RPO <=24 h after successful backup,
restore <=10 min with zero missing snapshot records. These targets await supervisor confirmation
and a measured drill; neither a named volume nor a successful restart proves backup/recovery.

## Failure diagnosis

Check `docker compose ... ps -a` and `logs migrate api db`. Liveness 200 with readiness 503 means
the process is alive but database connectivity or schema revision is not ready. Fix credentials,
DB health or the migration failure before exposing the API. Correlate application failures by
X-Request-ID and structured logs; do not copy credentials/raw payloads into incident records.
Dependency-download failures during build are network failures and must fail CI, not be hidden.
