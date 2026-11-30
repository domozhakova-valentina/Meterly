# Meterly — Traceability Matrix

**Owner:** Valentina Domozhakova · **Version:** CP2 foundation · 2026-11-30 · **Status:** Foundation verified locally; full acceptance/NFR verification planned

All full acceptance/NFR rows below remain **PLAN**. Component IDs refer to [architecture](../architecture/architecture.md), operation IDs to [OpenAPI](../../api/openapi.yaml), and ACs to `stories.md`. Planned AT IDs are retained from CP1. Partial foundation checks are recorded separately at the end; they do not establish complete story or NFR acceptance.

## Functional requirements

| Requirement | Component / diagram | Contract (operationId) | Planned test / expected evidence | Status |
|---|---|---|---|---|
| BR-001/003/004; US-001 / AC-001 | C-01/02/05; D-02/04 | createCustomer, getCustomer, createMeter, getMeter | AT-001: create and retrieve both records | PLAN |
| US-001 / AC-002–003 | C-01/02/05; D-02/04 | createMeter, getCustomer | AT-002: duplicate code; foreign-only ID denied | PLAN |
| BR-001/004; US-002 / AC-004 | C-01/03/05; D-05 | recordEvent, getUsage | AT-003: 201; correct usage; persistence | PLAN |
| US-002 / AC-005–007 | C-01/03/05; D-02/05 | recordEvent | AT-004: invalid integer, foreign-only entity, new historical event, clock-skew boundary; no writes | PLAN |
| BR-001; US-003 / AC-008–009 | C-03/05; D-05/06 | recordEvent | AT-005: identical retry, cross-month replay, payload conflict | PLAN |
| US-003 / AC-010 | C-03/05/06; D-04/05 | recordEvent | AT-006: concurrent same-ID requests; independent IDs across workspaces | PLAN |
| BR-001/002/004; US-004 / AC-011–012 | C-03/05/06; D-04 | getUsage | AT-007: reconciliation, customer/meter/month filters, empty period and historical fixture | PLAN |
| US-004 / AC-013 | C-01/03/05; D-02 | getUsage | AT-008: foreign-only customer/meter rejected; overlapping IDs scoped | PLAN |
| BR-003; US-005 / AC-014–015 | C-04/05; D-04 | setQuota, getQuota, getQuotaStatus | AT-009: create, read, update, one active policy | PLAN |
| US-005 / AC-016 | C-01/04/05; D-02/04 | setQuota | AT-010: negative/fractional/oversized limits, foreign entity, no mutation | PLAN |
| BR-003/004; US-006 / AC-017–019 | C-04/05; D-02/04 | getQuotaStatus | AT-011: below/at/above limit, zero limit, advisory snapshot | PLAN |
| US-006 / AC-020 | C-04/05; D-02/04 | getQuotaStatus | AT-012: missing policy returns not_configured and null limit fields; unknown entity 404 | PLAN |
| BR-002 | C-03; D-02 | getUsage | Independent reviewer reconciles sample totals | PLAN |
| BR-004 | C-01/02/03/04; D-02 | recordEvent, getUsage, getQuotaStatus | B-012: timed integration; target ≤30 min | PLAN |

## Non-functional requirements

| Requirement | Component / mechanism | Planned verification | Status |
|---|---|---|---|
| NFR-001 | C-01/03/04/06; D-02/04; ADR-002/003 | PERF-01: p95 and error rate at agreed load | PLAN |
| NFR-002 | C-03/05/06; D-04/05/06; ADR-002 | REL-01: 1,000 retries; 100 concurrent pairs, reconcile accepted events | PLAN |
| NFR-003 | C-01/05/06; D-02/03/04; ADR-001/002 | SEC-01: scoped access matrix, invalid keys, secret scan | PLAN |
| NFR-004 | C-05/06; D-03/04; ADR-002 | DATA-01: restart, backup age and restore drill | PLAN |
| NFR-005 | C-01/03/04; D-05/06; ADR-003 | REL-02: invalid input, conflict, dependency failure and recovery | PLAN |
| NFR-006 | C-07; D-03; ADR-001/003 | OPS-01: clean checkout, migration, seed, health and smoke | PLAN |
| NFR-007 | C-01; D-02/05/06 | OBS-01: 100 request logs, IDs/outcomes/duration, no secrets | PLAN |
| NFR-008 | C-07; ADR-001 | QA-01: CI, coverage baseline and subsequent gates | PLAN |
| NFR-009 | C-06/07; D-03; ADR-001/002 | RES-01: CPU/RAM/termination observation during PERF-01 | PLAN |

See [CP2 requirement clarifications](../architecture/architecture.md#cp2-requirement-clarifications) for proposed requirement clarifications. The call script is a preliminary integration smoke collection, not a substitute for the complete acceptance suite or NFR evidence.

## Step-1 foundation checks — 2026-11-30

Application/test source commit: `59e171a1590580cef53b0fec1ff60c062a6ac281`.
Environment: Windows, CPython 3.12.12, PostgreSQL 17.7 portable server on localhost, dependencies
from `uv.lock`. This is not the Linux 2-vCPU/4-GiB benchmark environment. Docker Engine/Desktop
was unavailable; Docker Compose CLI 2.39.4 was used only for configuration validation.

| Related requirement / component | Executed check | Local result |
|---|---|---|
| NFR-003/004/006; C-05/06 | `test_migrations_readiness_and_model_alignment`: empty/incompatible revision is unready; upgrade, Alembic model diff, downgrade and re-upgrade on PostgreSQL | PASS, foundation only |
| US-001 prerequisites; NFR-003/006; C-01/02/05 | `test_seed_is_repeatable_and_authentication_scopes_overlapping_ids`: repeatable provisioning, digest storage, missing/invalid/duplicate credentials, workspace derived from key | PASS; public registry and foreign-entity API acceptance remain PLAN |
| NFR-002/003/004/005; C-05/06 | `test_ledger_constraints_tenant_relationships_and_immutability`, `test_quota_bounds_are_enforced_by_postgresql`: composite FK/PK, quantity/quota bounds, immutable events, restrictive deletion and READ COMMITTED | PASS; event ingestion/idempotency/quota APIs not tested |
| US-002 prerequisites; NFR-005; C-01 | `test_quantity_is_a_strict_bounded_integer`, `test_invalid_timestamps_are_rejected`, `test_timestamp_normalizes_to_utc_without_losing_precision`, `test_identifiers_follow_contract`, `test_json_media_type_malformed_json_and_size_limits` | PASS; service-level month policy belongs to step 2 |
| NFR-005/007; C-01 | `test_errors_are_sanitized_and_correlated`, `test_request_log_has_outcome_and_duration_without_sensitive_values` | PASS, partial error/log sample; not the full 100-request OBS-01 |
| NFR-006; C-01/05/06 | Native CLI `alembic upgrade head`, key preparation and `meterly-seed` twice; real Uvicorn HTTP health/readiness/OpenAPI and request IDs | PASS; after stopping PostgreSQL, health stayed 200 and ready returned sanitized 503 |
| NFR-006/008; C-07 | Ruff lint/format, Mypy, lock consistency, Compose config, exact generated-credential scan of tracked/candidate files | PASS locally; container build/startup, CI and Gitleaks remain pending |

Executed commands from repository root (the test DB URL was supplied privately in the environment):

```powershell
.\.venv-app\Scripts\python.exe -m pytest -q --junitxml=tmp/foundation-junit.xml
.\.venv-app\Scripts\ruff.exe check .
.\.venv-app\Scripts\ruff.exe format --check .
.\.venv-app\Scripts\mypy.exe
# UV_PROJECT_ENVIRONMENT=.venv-app and project-local uv cache/runtime were set for these tools:
.\.tools\packages\bin\uv.exe lock --check --offline
# POSTGRES_PASSWORD was a non-secret validation placeholder for config only:
.\.tools\docker-compose.exe config --quiet
```

Results: **36 tests passed, 0 skipped**; Ruff lint/format passed (37 Python files); Mypy passed
(23 source files); lock/config validation passed; generated credentials had zero matches in
tracked/candidate files. One dependency deprecation warning remains: Starlette's TestClient warns
that its httpx adapter is deprecated in favor of httpx2. The local JUnit file is ignored temporary
evidence, not a published CI artifact. No coverage baseline, NFR load/recovery result or green CI
run is claimed; these remain steps 3–5.

Implementation self-review: target/implemented routes separated; schema and model compared by
Alembic against PostgreSQL; transactions, composite keys and credential handling reviewed; no
raw demo keys or local runtimes staged. AI-assisted implementation is disclosed for the owner's
final review. Changes use a feature branch, separate documentation/foundation commits and a draft
[PR #1](https://github.com/domozhakova-valentina/Meterly/pull/1); the owner must review before
merging. `main` and `cp1` are preserved.
