# CP4 acceptance test procedure and protocol (PSI)

Owner: Valentina Domozhakova. Date: 26 December 2026. Version: CP4.

## Test record

| Item | Value |
|---|---|
| Tested source | `3e7d762ee232196fe0fda0509147343469144216` |
| API image | [Recorded digest](../quality/evidence/performance/image.txt) |
| Test executor | Valentina Domozhakova |
| Environment | Windows, Docker Desktop Linux engine, PostgreSQL 17.7. Functional stack `meterly-cp4-a2b9509b` on port 18021; performance stack `meterly-perf-93f049ab` on port 18010. |
| Test suites | [Hosted CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552), [local JUnit](../quality/evidence/local-quality/junit.xml), [full smoke log](../quality/evidence/operations/smoke.txt), [quality report](../quality/report.md) |

## Preparation and cleanup

1. Follow the [README](../../README.md#run-locally) to start the API and database, apply migrations and seed demo workspaces A and B.
2. Confirm that `/health` returns 200 and `/ready` returns 200. Use the local key for the active workspace.
3. Use fresh customer, meter and event IDs for each manual case. Use test timestamps in the current UTC month. The integration suite uses a controlled clock for month-boundary cases.
4. Run the [test commands](../quality/test-strategy.md) or use Swagger and the [API examples](../api/api.md) to reproduce individual cases. The CP4 automated checks use a disposable stack.
5. Stop manual test containers with `docker compose down`. To start from an empty database, use a new disposable project and new credentials. The automated suites clean up their schemas or project volumes.

## Acceptance cases and results

All cases below are covered by the passing local and hosted automated tests. The exact test names and their links to acceptance criteria are in the [traceability matrix](../requirements/traceability.md). The CP4 HTTP smoke and access/retry checks provide additional evidence for the main scenarios.

| ID / requirements | Steps | Expected result | Observed result and status |
|---|---|---|---|
| AT-001 · US-001, AC-001, NFR-004/006 | 1. In A, create a customer and a meter. 2. Read both. | Creates 201, reads 200 with the supplied values. | The full [smoke test](../quality/evidence/operations/smoke.txt) created and read both entities. PASS |
| AT-002 · US-001, AC-002/003, NFR-003 | 1. Repeat meter creation. 2. With key B, read A's private customer. 3. Read a shared ID. | Duplicate 409, foreign ID 404, shared ID resolves to B. | Registry conflict and tenant-scope tests passed. [JUnit](../quality/evidence/local-quality/junit.xml), [access matrix](../quality/evidence/operations/sec-01.json). PASS |
| AT-003 · US-002, AC-004, NFR-004 | 1. Read an empty pair. 2. Submit e1, quantity 3. 3. Read usage. | 201, used 3 and one contribution. | Event acceptance and exact breakdown tests passed. [JUnit](../quality/evidence/local-quality/junit.xml). PASS |
| AT-004 · US-002, AC-005/006/007, NFR-003/005 | 1. Submit zero and negative quantities. 2. Use foreign entities. 3. Submit invalid times at controlled boundaries. | 422 for invalid inputs, 404 for foreign data, totals unchanged. | Validation, time-boundary and isolation tests passed. Seven invalid inputs left totals unchanged. [Invalid cases](../quality/evidence/operations/rel-02-invalid.json), [access matrix](../quality/evidence/operations/sec-01.json). PASS |
| AT-005 · US-003, AC-008/009, NFR-002 | 1. Replay e1 with its original fields. 2. Change the quantity with the same ID. 3. Read usage. | Replay 200, changed payload 409, e1 counted once. | The full smoke test returned 200 and 409. The larger run completed 1,000 identical retries. [Smoke](../quality/evidence/operations/smoke.txt), [REL-01](../quality/evidence/operations/rel-01.json). PASS |
| AT-006 · US-003, AC-010, NFR-002 | 1. Send two identical requests concurrently. 2. Read stored contributions. | One accepted and one replay, one contribution. | 100 concurrent same-ID pairs passed. SQL count and sum for the complete fixture were both 1,000. [Reconciliation](../quality/evidence/operations/db-reconciliation.txt). PASS |
| AT-007 · US-004, AC-011/012, NFR-001 | 1. Store quantities 3 and 2 for a pair. 2. Add unrelated records. 3. Read matching month and empty period. | Used 5, exactly two contributions, empty period zero. | Breakdown, period/filter and empty-period tests passed. [JUnit](../quality/evidence/local-quality/junit.xml). PASS |
| AT-008 · US-004, AC-013, NFR-003 | 1. Read A's private usage from B. 2. Read the shared pair in A and B. | Private usage 404; each workspace sees its own data. | Shared totals were 3 and 7, and unauthorized access returned 404. [SEC-01](../quality/evidence/operations/sec-01.json). PASS |
| AT-009 · US-005, AC-014/015, NFR-003/006 | 1. Set quota to 10. 2. Read it. 3. Update to 20 and read status. | Both writes 200, one active limit, new limit 20. | Quota update and retrieval tests passed. [JUnit](../quality/evidence/local-quality/junit.xml). PASS |
| AT-010 · US-005, AC-016, NFR-003/005 | 1. Set quota to 10. 2. Try -1 and 1.5. 3. Attempt foreign change. 4. Read valid quota. | Invalid values 422, foreign update 404, limit stays 10. | Invalid and access checks rejected the writes and preserved the quota. [Invalid cases](../quality/evidence/operations/rel-02-invalid.json), [SEC-01](../quality/evidence/operations/sec-01.json). PASS |
| AT-011 · US-006, AC-017/018/019, NFR-001/005 | 1. Set limit 10. 2. Bring usage to 8, 10, 13 and read status after each write. 3. Set a zero limit on an empty pair. | Remaining 2, 0, 0; reached false, true, true. Zero limit is reached at zero usage. | HTTP smoke verified 8/10/13. Zero-limit and boundary tests passed. [Smoke](../quality/evidence/operations/smoke.txt), [JUnit](../quality/evidence/local-quality/junit.xml). PASS |
| AT-012 · US-006, AC-020, NFR-005 | 1. Record usage on a pair with no quota. 2. Read status. | 200, not_configured, actual used value, three null quota fields. | The smoke test and automated missing-quota test passed. [Smoke](../quality/evidence/operations/smoke.txt), [JUnit](../quality/evidence/local-quality/junit.xml). PASS |

## Operational acceptance

| Check | Observed result | Status |
|---|---|---|
| PERF-01 / RES-01 | 6,002 successful requests, p95 and resource thresholds met. [Results](../quality/evidence/performance/results.json) | PASS on recorded environment |
| REL-01 / SEC-01 / REL-02 | Retry, concurrency, access, validation and DB outage tests passed. [Evidence](../quality/evidence/operations/) | PASS |
| DATA-01 | All five table counts and checksums matched after restore. 2.782 s. [Report](../quality/evidence/operations/data-01.json) | PASS snapshot recovery |
| OBS-01 | 100 matching request logs. [Log sample](../quality/evidence/operations/obs-01.json) | PASS |
| QA-01 | 85 tests and both line coverage gates passed. [Quality report](../quality/report.md#automated-quality-checks) | PASS tested source |
| OPS-01 | Automated startup passed. No independent reviewer record. | BLOCKED independent confirmation |
| Candidate delivery | [CI and deployment](../quality/report.md#candidate-deployment) passed for `9295cf4`. | PASS for candidate |
| Rollback | [Initial quota and backup](#rollback-baseline) recorded. No rollback run recorded. | BLOCKED |
| Final CP4 delivery | CP4 submission SHA and hosted run absent. | BLOCKED |

Business requirement BR-001 is covered by the accepted usage scenarios and BR-003 by the quota scenarios. The event report contains the breakdown needed for BR-002. Independent reconstruction of the total is unrecorded. The automated sample integration for BR-004 completed in 0.657 s after startup ([timed sample](../quality/evidence/operations/timed-sample.json)). Independent integration time is unrecorded.

## Rollback baseline

On 26 December 2026, Valentina Domozhakova checked the quota on `meterly-test` after the [deployment of 9295cf4](../quality/report.md#candidate-deployment). The status request used customer `rollback-cp4` and meter `jobs-cp4` for December 2026 UTC.

| Field | Value before rollback |
|---|---|
| `used` | 8 |
| `limit` | 10 |
| `remaining` | 2 |
| `reached` | false |

The operator saved the response as `quota-before-rollback.json` and a local PostgreSQL dump as `before-rollback-20261226-201608.dump` (13,919 bytes). These values come from the operator's report. The dump stays outside Git. The separate restore test in DATA-01 used a different snapshot.

## Conclusion

All 12 functional acceptance cases passed on the tested application. No blocking functional defect was recorded. The [release acceptance record](../quality/report.md#release-acceptance-status) lists the evidence required for the overall release decision.
