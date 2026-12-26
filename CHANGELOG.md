# Meterly changelog

Valentina Domozhakova · [Checkpoint versions](README.md#project-and-checkpoints)

## CP4 — Release candidate

- Added scripts to measure API response times and resource use, test concurrent retries and check workspace isolation.
- Added a backup and restore check that compares row counts and checksums for all five tables.
- Updated the Alpine base image and fixed five issues reported by the [Trivy scan](docs/quality/report.md#security-update).
- Documented [deployment and recovery](docs/operations/runbook.md) and tested [rollback and redeployment](docs/acceptance/psi.md#rollback-baseline) on `meterly-test`.

The [quality report](docs/quality/report.md) covers the test runs and the candidate `84a6cd6`.

### Known limitations and warnings

| Severity | Item | Workaround or constraint |
|---|---|---|
| Low | Monthly reports include every matching event. | Request only the customer, meter and month you need. |
| Low | pytest could not write to its local cache. | Use a writable cache directory with `-o cache_dir=tmp/pytest-cache`. |
| Low | Starlette warned that its test client is deprecated. | The tests passed with the versions in `uv.lock`. |

## CP3 — Working MVP

- Added customer and meter APIs and monthly quotas.
- Added PostgreSQL tests, coverage checks, OpenAPI validation and security scans.
- Published a verified container image to GHCR and deployed it to the test environment.

## CP2 — Architecture and first working flow

Added the database schema, API keys for each workspace, event recording, retry handling and monthly usage reports. [CP2 test results](docs/quality/cp2-results.json).

## CP1 — Product scope

Defined the two user journeys, six MVP stories and their [acceptance criteria](docs/requirements/stories.md).
