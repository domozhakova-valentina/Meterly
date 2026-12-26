# Requirements and test mapping

Valentina Domozhakova · CP4 · [Test results](../acceptance/psi.md) · [JUnit](../quality/evidence/local-quality/junit.xml)

The [architecture](../architecture/architecture.md) defines the component and diagram IDs. The operation names come from [OpenAPI](../../api/openapi.yaml).

## User stories

| Requirement | Components / diagrams | OpenAPI operation | Acceptance and automated test |
|---|---|---|---|
| US-001 / AC-001 · BR-001/003/004 | C-01/02/05 · D-02/04 | `createCustomer`, `getCustomer`, `createMeter`, `getMeter` | AT-001 · `test_registered_entities_can_be_retrieved_and_used_for_metering` |
| US-001 / AC-002/003 | C-01/02/05 · D-02/04 | `createCustomer`, `getCustomer`, `createMeter`, `getMeter` | AT-002 · `test_registry_conflicts_and_missing_records_are_workspace_scoped`, `test_registry_validates_input_and_requires_workspace_credentials` |
| US-002 / AC-004 · BR-001/004 | C-01/03/05 · D-05 | `recordEvent`, `getUsage` | AT-003 · `test_event_retry_conflict_and_consistent_breakdown`, [SEC-01](../quality/evidence/operations/sec-01.json) |
| US-002 / AC-005–007 | C-01/03/05 · D-02/05 | `recordEvent` | AT-004 · `test_invalid_event_quantities_never_change_usage`, `test_workspace_isolation_and_credentials`, `test_month_boundary_replay_and_new_historical_event`, `test_new_event_cannot_cross_month_even_with_skew`, `test_skew_boundary` |
| US-003 / AC-008/009 · BR-001 | C-03/05 · D-05/06 | `recordEvent` | AT-005 · `test_event_retry_conflict_and_consistent_breakdown`, `test_month_boundary_replay_and_new_historical_event`, `test_every_canonical_field_is_part_of_replay_identity` |
| US-003 / AC-010 | C-03/05/06 · D-04/05 | `recordEvent` | AT-006 · `test_concurrent_same_id_is_counted_once` |
| US-004 / AC-011/012 · BR-001/002/004 | C-03/05/06 · D-04 | `getUsage` | AT-007 · `test_event_retry_conflict_and_consistent_breakdown`, `test_usage_half_open_boundaries_filters_and_new_connections` |
| US-004 / AC-013 | C-01/03/05 · D-02 | `getUsage` | AT-008 · `test_workspace_isolation_and_credentials`, [SEC-01](../quality/evidence/operations/sec-01.json) |
| US-005 / AC-014/015 · BR-003 | C-04/05 · D-04 | `setQuota`, `getQuota`, `getQuotaStatus` | AT-009 · `test_quota_can_be_set_updated_and_read` |
| US-005 / AC-016 | C-01/04/05 · D-02/04 | `setQuota` | AT-010 · `test_invalid_limits_leave_previous_quota_unchanged`, `test_quota_limits_and_usage_are_workspace_scoped` |
| US-006 / AC-017–019 · BR-003/004 | C-04/05/06 · D-04 | `getQuotaStatus` | AT-011 · `test_quota_status_tracks_usage_without_blocking_events`, `test_missing_and_zero_limits_are_distinct`, `test_quota_usage_uses_utc_month_boundaries` |
| US-006 / AC-020 | C-04/05 · D-04 | `getQuotaStatus` | AT-012 · `test_missing_and_zero_limits_are_distinct` |

## Business requirements

| Business requirement | Evidence |
|---|---|
| BR-001 Correct accounting | AT-001–008 and [retry and usage report](../quality/evidence/operations/rel-01.json) |
| BR-002 Explainable usage | AT-007/008 and [event breakdown](../quality/evidence/operations/rel-01.json) |
| BR-003 Quota decisions | AT-009–012 and [HTTP smoke](../quality/evidence/operations/smoke.txt) |
| BR-004 Integration time | [Timed automated sample](../quality/evidence/operations/timed-sample.json) and [clean checkout](../quality/evidence/operations/ops-01.txt) |

## Non-functional requirements

| Requirement | Components / diagrams / ADRs | Evidence |
|---|---|---|
| NFR-001 | C-01/03/04/06 · D-02/04 · ADR-002/003 | [PERF-01](../quality/evidence/performance/results.json) |
| NFR-002 | C-03/05/06 · D-04/05/06 · ADR-002 | [REL-01](../quality/evidence/operations/rel-01.json) and [DB reconciliation](../quality/evidence/operations/db-reconciliation.txt) |
| NFR-003 | C-01/02/03/04/05/06 · D-02/04 · ADR-001/002 | [SEC-01](../quality/evidence/operations/sec-01.json), [CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552/artifacts/16627904777) |
| NFR-004 | C-05/06 · D-03/04 · ADR-002 | [Restart check](../quality/evidence/operations/restart.json), [DATA-01](../quality/evidence/operations/data-01.json) |
| NFR-005 | C-01/03/04 · D-05/06 · ADR-003 | [Invalid input results](../quality/evidence/operations/rel-02-invalid.json), [outage](../quality/evidence/operations/rel-02-outage.json), `test_uncertain_commit_returns_503_then_retry_resolves` |
| NFR-006 | C-07 · D-03 · ADR-001/003 | [OPS-01 README walkthrough](../quality/evidence/operations/ops-01.txt), [CI clean checkout](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938/job/160623187264), [acceptance status](../acceptance/psi.md#operational-acceptance) |
| NFR-007 | C-01 · D-02/05/06 | [OBS-01](../quality/evidence/operations/obs-01.json) |
| NFR-008 | C-07 · ADR-001/003 | [QA-01 local tests](../quality/evidence/local-quality/junit.xml), [coverage](../quality/evidence/local-quality/coverage.json), [Candidate CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938) |
| NFR-009 | C-06/07 · D-03 · ADR-001/002 | [RES-01](../quality/evidence/performance/results.json), [samples](../quality/evidence/performance/resources.jsonl) |

[Assessment of the release candidate](../quality/report.md#release-acceptance-status)
