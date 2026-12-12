# Requirements and test mapping

Owner: Valentina Domozhakova. Version: CP3.

The tests below passed in [hosted CI](../quality/report.md). See the [acceptance procedure and trial results](../acceptance/psi.md) for the manual steps and the test deployment. Component IDs are in [architecture](../architecture/architecture.md) and operation IDs are in [OpenAPI](../../api/openapi.yaml).

## User stories

| Requirement | Components and diagrams | OpenAPI operations | Acceptance case and automated evidence |
|---|---|---|---|
| US-001 / AC-001 · BR-001, BR-003, BR-004 | C-01/02/05 · D-02/04 | `createCustomer`, `getCustomer`, `createMeter`, `getMeter` | AT-001 · `test_registered_entities_can_be_retrieved_and_used_for_metering` |
| US-001 / AC-002–003 | C-01/02/05 · D-02/04 | `createMeter`, `getCustomer` | AT-002 · `test_registry_conflicts_and_missing_records_are_workspace_scoped`, `test_registry_validates_input_and_requires_workspace_credentials` |
| US-002 / AC-004 · BR-001, BR-004 | C-01/03/05 · D-05 | `recordEvent`, `getUsage` | AT-003 · `test_event_retry_conflict_and_consistent_breakdown` |
| US-002 / AC-005–007 | C-01/03/05 · D-02/05 | `recordEvent` | AT-004 · `test_invalid_event_quantities_never_change_usage`, `test_workspace_isolation_and_credentials`, `test_month_boundary_replay_and_new_historical_event`, `test_skew_boundary` |
| US-003 / AC-008–009 · BR-001 | C-03/05 · D-05/06 | `recordEvent` | AT-005 · `test_event_retry_conflict_and_consistent_breakdown`, `test_month_boundary_replay_and_new_historical_event`, `test_every_canonical_field_is_part_of_replay_identity` |
| US-003 / AC-010 | C-03/05/06 · D-04/05 | `recordEvent` | AT-006 · `test_concurrent_same_id_is_counted_once` |
| US-004 / AC-011–012 · BR-001, BR-002, BR-004 | C-03/05/06 · D-04 | `getUsage` | AT-007 · `test_event_retry_conflict_and_consistent_breakdown`, `test_usage_half_open_boundaries_filters_and_new_connections` |
| US-004 / AC-013 | C-01/03/05 · D-02 | `getUsage` | AT-008 · `test_workspace_isolation_and_credentials` |
| US-005 / AC-014–015 · BR-003 | C-04/05 · D-04 | `setQuota`, `getQuota`, `getQuotaStatus` | AT-009 · `test_quota_can_be_set_updated_and_read` |
| US-005 / AC-016 | C-01/04/05 · D-02/04 | `setQuota` | AT-010 · `test_invalid_limits_leave_previous_quota_unchanged`, `test_quota_limits_and_usage_are_workspace_scoped` |
| US-006 / AC-017–019 · BR-003, BR-004 | C-04/05 · D-02/04 | `getQuotaStatus` | AT-011 · `test_quota_status_tracks_usage_without_blocking_events`, `test_missing_and_zero_limits_are_distinct`, `test_quota_usage_uses_utc_month_boundaries` |
| US-006 / AC-020 | C-04/05 · D-02/04 | `getQuotaStatus` | AT-012 · `test_missing_and_zero_limits_are_distinct` |

BR-002 still needs an independent reviewer to reproduce the demo total from the event breakdown.
BR-004 still needs a timed run of B-012. The target is at most 30 minutes after the service is up.

## Non-functional requirements

| Requirement | Components and decisions | Check |
|---|---|---|
| NFR-001 · Response times | C-01/03/04/06 · D-02/04 · ADR-002/003 | PERF-01 · Full load and p95. |
| NFR-002 · Safe retries | C-03/05/06 · D-04/05/06 · ADR-002 | REL-01 · Concurrent retry test and larger retry workload. |
| NFR-003 · Workspace isolation | C-01/02/03/04/05/06 · D-02/04 · ADR-001/002 | SEC-01 · API access tests and secret scan. |
| NFR-004 · Persistence and recovery | C-05/06 · D-03/04 · ADR-002 | DATA-01 · Restart, backup and restore. |
| NFR-005 · Failure handling | C-01/03/04 · D-05/06 · ADR-003 | REL-02 · Invalid requests, uncertain commits and database outage. |
| NFR-006 · Reproducible setup | C-07 · D-03 · ADR-001/003 | OPS-01 · Start from a clean checkout and run the demo. |
| NFR-007 · Request logs | C-01 · D-02/05/06 | OBS-01 · Verify logging for 100 requests. |
| NFR-008 · Quality | C-07 · ADR-001/003 | QA-01 · CI tests, coverage, builds, contract validation and security scans. |
| NFR-009 · CPU and memory | C-06/07 · D-03 · ADR-001/002 | RES-01 · Measure peak resources during PERF-01. |

See the [NFR register](nfr.md) for thresholds and the [quality report](../quality/report.md#nfr-evidence-and-cp4-checks) for results and the remaining work.
