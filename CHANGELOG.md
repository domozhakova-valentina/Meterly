# Meterly changes

## CP3 — Working MVP

The verified application build is linked in the [CP3 delivery record](README.md#cp3-delivery-evidence).

- Added customer and meter registration and reads through `/v1`.
- Added monthly quota settings and current-month quota status.
- Added PostgreSQL tests for the new endpoints, OpenAPI validation, coverage checks and security scans.
- Published the image from `main` to GHCR and deployed it by digest to `meterly-test`.
- Recorded the hosted verification results and the trial acceptance run.

The MVP still uses one provisioned API key per workspace, UTC calendar months and whole event
breakdowns. The host application decides what to do when an allowance is reached. Billing and
automatic blocking are outside the agreed scope. Full load, recovery and rollback checks belong to CP4.

## CP2 — Architecture and first working flow

Added the architecture diagrams and decision records, the database schema, and working event
ingestion, retries and monthly usage. The original results are in the [CP2 record](README.md#cp2-submission-record).
