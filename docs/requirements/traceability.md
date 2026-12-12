# Meterly traceability

Owner: Valentina Domozhakova. Version: CP2 review, 2026-12-01.
Status: CP2 documentation package prepared; local verification passed; hosted CI/acceptance not recorded.

PASS below means the listed local cases passed, not supervisor acceptance or full NFR acceptance.
PARTIAL means some mechanisms/cases work but the complete target has not been measured.
PLAN marks later work. The current test baseline and environment are in
[test strategy](../quality/test-strategy.md). Component IDs and diagrams are in
[architecture](../architecture/architecture.md); operation IDs are in [OpenAPI](../../api/openapi.yaml).

## Functional requirements

| Requirement | Component / diagram | Operation | Tests / evidence | Status |
|---|---|---|---|---|
| BR-001/003/004; US-001 / AC-001 | C-01/02/05; D-02/04 | createCustomer, getCustomer, createMeter, getMeter | AT-001: `test_registered_entities_can_be_retrieved_and_used_for_metering` verifies registration, retrieval and usage for the new records | PASS locally |
| US-001 / AC-002–003 | C-01/02/05; D-02/04 | createCustomer, getCustomer, createMeter, getMeter | AT-002: `test_registry_conflicts_and_missing_records_are_workspace_scoped` and `test_registry_validates_input_and_requires_workspace_credentials` cover duplicates, workspace isolation, credentials and invalid inputs | PASS locally |
| BR-001/004; US-002 / AC-004 | C-01/03/05; D-05 | recordEvent, getUsage | AT-003: `test_event_retry_conflict_and_consistent_breakdown`; container restart check | PASS |
| US-002 / AC-005–007 | C-01/03/05; D-02/05 | recordEvent | AT-004: `test_invalid_event_quantities_never_change_usage`, `test_workspace_isolation_and_credentials`, month/skew tests | PASS |
| BR-001; US-003 / AC-008–009 | C-03/05; D-05/06 | recordEvent | AT-005: event/replay/conflict, UTC-equivalent timestamp, cross-month replay | PASS |
| US-003 / AC-010 | C-03/05/06; D-04/05 | recordEvent | AT-006: `test_concurrent_same_id_is_counted_once` forces identical and conflicting races; same ID independent across workspaces | PASS for AC-010; full NFR workload pending |
| BR-001/002/004; US-004 / AC-011–012 | C-03/05/06; D-04 | getUsage | AT-007: exact sum/order, empty/historical periods, half-open boundaries, customer/meter filters | PASS |
| US-004 / AC-013 | C-01/03/05; D-02 | getUsage | AT-008: `test_workspace_isolation_and_credentials` | PASS for CP2 endpoints |
| BR-003; US-005 / AC-014–015 | C-04/05; D-04 | setQuota, getQuota, getQuotaStatus | AT-009: `test_quota_can_be_set_updated_and_read` | PASS locally |
| US-005 / AC-016 | C-01/04/05; D-02/04 | setQuota | AT-010: `test_invalid_limits_leave_previous_quota_unchanged` and `test_quota_limits_and_usage_are_workspace_scoped` | PASS locally |
| BR-003/004; US-006 / AC-017–019 | C-04/05; D-02/04 | getQuotaStatus | AT-011: `test_quota_status_tracks_usage_without_blocking_events`, `test_missing_and_zero_limits_are_distinct` and `test_quota_usage_uses_utc_month_boundaries` | PASS locally |
| US-006 / AC-020 | C-04/05; D-02/04 | getQuotaStatus | AT-012: `test_missing_and_zero_limits_are_distinct` | PASS locally |
| BR-002 | C-03; D-02 | getUsage | Independent reviewer reconciles the prepared demo total | PLAN |
| BR-004 | C-01/02/03/04; D-02 | recordEvent, getUsage, getQuotaStatus | B-012: timed full integration, target <=30 min | PLAN, CP3–4 |

Test functions are in `tests/test_metering.py`, `tests/test_quotas.py`, `tests/test_quality.py`,
`tests/test_postgres_foundation.py`, `tests/test_foundation.py` and `tests/test_time_rules.py`.
AT IDs preserve the acceptance plan; they do not imply every future MVP endpoint exists.

## Non-functional requirements

All NFRs are Must, owned by Valentina. Thresholds and conditions remain in [nfr.md](nfr.md).

| Requirement | Component / diagram / ADR | Verification and current evidence | Status |
|---|---|---|---|
| NFR-001 | C-01/03/04/06; D-02/04; ADR-002/003 | PERF-01: agreed load/p95/error-rate measurement | PLAN |
| NFR-002 | C-03/05/06; D-04/05/06; ADR-002 | REL-01: uniqueness, forced race and replay checked; 1,000 retries/100 pairs not yet run | PARTIAL |
| NFR-003 | C-01/05/06; D-02/03/04; ADR-001/002 | SEC-01: CP2 auth/isolation and local Gitleaks checks; complete MVP matrix pending | PARTIAL |
| NFR-004 | C-05/06; D-03/04; ADR-002 | DATA-01: restart preservation checked; timed backup/restore pending | PARTIAL |
| NFR-005 | C-01/03/04; D-05/06; ADR-003 | REL-02: strict input, 4xx/500/503 contract, uncertain commit and DB outage checked; CP3 cases pending | PARTIAL |
| NFR-006 | C-07; D-03; ADR-001/003 | OPS-01: Compose migration/seed/smoke checked; final clean-checkout/submitted-SHA run pending | PARTIAL |
| NFR-007 | C-01; D-02/05/06 | OBS-01: `test_100_request_logs_have_ids_outcomes_and_no_sensitive_data` samples 100 ingestion/replay logs | PASS for the local sample |
| NFR-008 | C-07; ADR-001 | QA-01: local Ruff/Mypy/tests/coverage; hosted workflow and failing-check experiment pending | PARTIAL |
| NFR-009 | C-06/07; D-03; ADR-001/002 | RES-01: CPU/memory/OOM measurement under PERF-01 | PLAN |

## Evidence and remaining submission work

Measured source commit: `4151579d73a7a4531474b72a1e6af8cde31bdbef`.
The current baseline is 70 passing tests, 91.99% application line coverage and 97.10% services
line coverage. [Baseline metrics](../quality/cp2-results.json) and
[sanitized JUnit](../quality/cp2-junit.xml) are included in the package; the full local coverage
reports remain under ignored `reports/`. These are local results, not hosted CI artifacts.

`scripts/check_stack.py` uses a randomly named Compose project and a separate volume to test
migrations, repeated seed, HTTP smoke, restart preservation and DB outage. It removes only its
own resources. `scripts/smoke_api.py --full` passed against Uvicorn and a disposable PostgreSQL 17.7
container. It registers fresh entities, records and replays usage, and verifies the quota status as
usage reaches and exceeds the limit.

The submission key is recorded only in README. Hosted CI and its failing-check demonstration
are not executed; the work branch had zero Actions runs on 2026-12-01. PR #1 is closed and no
alternative review approval is recorded. The submission tag and supervisor decision are not
recorded. These items limit formal CP2 acceptance; they do not change the local PASS results.
