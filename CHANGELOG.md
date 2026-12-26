# Meterly changes

Owner: Valentina Domozhakova.

## CP4 — Release candidate

- Added reproducible load, reliability, access, logging and recovery checks.
- Recorded latency and resource measurements for 6,002 successful requests.
- Confirmed that 1,000 retries and 100 concurrent request pairs produce the expected unique events.
- Restored a PostgreSQL backup and compared row counts and checksums with the source database.
- Updated the acceptance protocol, traceability, operating instructions and demo.

The candidate `9295cf4` passed CI, readiness and the full smoke test on `meterly-test`. The load and recovery results cover the earlier image from `3e7d762`. See the [quality report](docs/quality/report.md).

### Known limitations and test warnings

| Severity | Item | Workaround or constraint |
|---|---|---|
| Low | Usage returns the full monthly event breakdown without pagination. | Query one customer, meter and month at a time. |
| Low | Local pytest cache permission warning. | Use a writable cache directory with `-o cache_dir=tmp/pytest-cache`. |
| Low | Starlette test-client deprecation warning. | The existing test client passed all tests with the locked dependencies. |

The service uses one provisioned API key per workspace and UTC calendar months. Quotas are advisory. See the [API guide](docs/api/api.md). Evidence of the release checks is in the [quality report](docs/quality/report.md#release-acceptance-status).

## CP3 — Working MVP

- Added customer and meter APIs and monthly quotas.
- Added PostgreSQL tests, coverage gates, OpenAPI validation and security scans.
- Published a verified container image to GHCR and deployed it to the test environment.

## CP2 — Architecture and first working flow

Added architecture diagrams and ADRs, the database schema, workspace authentication and the first event ingestion, retry and monthly reporting scenario. [CP2 test results](docs/quality/cp2-results.json).
