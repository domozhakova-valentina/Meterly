# CP4 acceptance test procedure and results (PSI)

Valentina Domozhakova · 26 December 2026 · Release candidate `84a6cd6`

## Test runs

| Date | Build and environment | Who ran the checks |
|---|---|---|
| 22 December | `3e7d762ee232196fe0fda0509147343469144216` · [Image](../quality/evidence/performance/image.txt) · Windows, Docker Desktop, PostgreSQL 17.7, Python 3.12.12 | Valentina Domozhakova ran [pytest](../quality/evidence/local-quality/junit.xml) and the [HTTP checks](../quality/evidence/operations/smoke.txt) on a separate stack at port 18021. |
| 26 December | `84a6cd6c1dce7bce81202ab5993697d67f56ecbc` · [Image](../../README.md#delivery-record) · [GitHub Actions](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938) and Windows with Docker Desktop | GitHub Actions repeated the automated tests. I ran the deployment and rollback on `meterly-test`. Codex ran the [clean checkout check](../quality/evidence/operations/ops-01.txt) separately. |

The [quality report](../quality/report.md) lists the environment and the changes between builds. The [test mapping](../requirements/traceability.md#user-stories) links each case to its test function.

## Preparation and cleanup

1. Follow the [README](../../README.md#run-locally). Compose applies the migration and the seed creates workspaces A and B. Check that `/health` and `/ready` both return 200.
2. For manual checks, open [Swagger UI](http://127.0.0.1:8000/docs). Use **Authorize** with the key for A from `.local/demo-keys.json`. Switch to B's key for the access checks.
3. Start each case with fresh IDs and zero usage unless the case specifies existing data. Use the current UTC month. The [automated tests](../quality/test-strategy.md) set the clock for the November boundary cases.
4. Run each case in a separate test database or use new IDs for the next case. When finished, run `docker compose down`. The automated suite removes its temporary schemas and the HTTP checks remove their test volume.

## Acceptance cases and results

All 12 cases passed. The table uses the quantities from the actual test runs.

| Case and requirements | Steps | Expected result | Observed result |
|---|---|---|---|
| AT-001 · US-001, AC-001, NFR-004/006 | 1. Create `new-client` and `new-tasks` with unit `task` in A. 2. Read both records. 3. Send an event for 5 units. | Both creates return 201. Reads return 200 with the same values. Usage is 5. | Both records matched the inputs. The first event returned 201 and usage was 5. |
| AT-002 · US-001, AC-002/003, NFR-003 | 1. Repeat the registration in A. 2. Read the IDs in B. 3. Register them in B and read again. | Duplicate IDs return 409 in A. B gets 404 before registration and 200 after its own 201. | Both tests returned 409 in A and 404 in B. B created and read its own records. |
| AT-003 · US-002, AC-004, NFR-004 | 1. Check that `c1` and `requests` have zero usage in A. 2. Send `shared-1` for 3 units. 3. Read usage. | The event returns 201 and the total is 3. | A reported 3 units in the [access test](../quality/evidence/operations/sec-01.json). |
| AT-004 · US-002, AC-005–007, NFR-003/005 | 1. Start with 3 units on A's private pair. Send events with quantities 0, −1 and 1.5. 2. Try a past month and a time five minutes ahead. 3. Use B's key to send an event for A's private pair. | Invalid inputs return 422. The foreign pair returns 404. Usage stays at 3. | All five invalid events and the foreign write failed as expected. The [validation check](../quality/evidence/operations/rel-02-invalid.json) confirmed the original total. |
| AT-005 · US-003, AC-008/009, NFR-002 | 1. Send `e1` for 5 units. 2. Retry with the same instant in a different time zone. 3. Change the quantity to 9 and retry. | The responses are 201, 200 and 409. Only the original 5 units count. | The report listed `e1` once with quantity 5. A [separate run](../quality/evidence/operations/rel-01.json) repeated one event 1,000 times. |
| AT-006 · US-003, AC-010, NFR-002 | 1. Send one event and retry it 1,000 times. 2. Submit two identical requests simultaneously for each of 100 new IDs. 3. Add 899 other events and compare the report with the database. | Each pair gives one 201 and one 200. The report contains 1,000 unique events. | All 100 pairs passed. The [database check](../quality/evidence/operations/db-reconciliation.txt) found 1,000 events and 1,000 units across the full dataset. |
| AT-007 · US-004, AC-011/012, NFR-001 | 1. Send `e1` for 5 units, retry it and add `e0` for 2. 2. Read November and an empty October. 3. In a separate test, add 1,000,000,000 units at each boundary and 5 units in November. Add events for other pairs. | November shows 7 from two events. October shows 0. Only the event at the start of November and the 5-unit event count for this pair. | The report listed `e0` and `e1` once each. October was empty. The boundary test counted 1,000,000,005 units for the selected pair. |
| AT-008 · US-004, AC-013, NFR-003 | 1. Read `a_only` and `a_jobs` with B's key. 2. Read `c1` and `requests` with each key. | The private pair returns 404. The shared pair shows 3 in A and 7 in B. | B received 404 for the private pair. The two [totals](../quality/evidence/operations/sec-01.json) were 3 and 7. |
| AT-009 · US-005, AC-014/015, NFR-003/006 | 1. Set the limit to 10 and read it. 2. Change it to 20. 3. Read the quota and its status. | Both writes return 200. The reads show one current limit, first 10 and then 20. | The quota and status returned the same limit after each change. |
| AT-010 · US-005, AC-016, NFR-003/005 | 1. Set A's private limit to 10. 2. Try −1 and 1.5. 3. Try to change the limit with B's key. 4. Read it with A's key. | The invalid values return 422 and the foreign write returns 404. A still sees 10. | All three writes failed. The [validation check](../quality/evidence/operations/rel-02-invalid.json) confirmed that the limit stayed at 10. |
| AT-011 · US-006, AC-017–019, NFR-001/005 | 1. Set a limit of 10. 2. Add 8, 2 and 3 units, checking status after each event. 3. Set a zero limit on an empty pair. | Remaining units are 2, 0 and 0. The `reached` flag is false, true and true. A zero limit is reached immediately. | The [smoke test](../quality/evidence/operations/smoke.txt) accepted all three events. Usage reached 13. The zero-limit test returned true at zero usage. |
| AT-012 · US-006, AC-020, NFR-005 | 1. Record 5 units on a pair without a quota. 2. Request status. | The response is 200 with `not_configured`, `used` equal to 5 and three null quota fields. | The test returned 5 units with null `limit`, `remaining` and `reached`. The full smoke test also passed with 8 units. |

## Operational acceptance

The [quality report](../quality/report.md#non-functional-requirements) gives the results for all nine non-functional requirements. The [timed integration](../quality/evidence/operations/timed-sample.json) took 0.657 seconds after startup against a 30-minute target.

For OPS-01, Codex followed the README on a fresh clone using Python 3.12.10 and a separate Compose project on port 18021. Both containers were healthy, migrations and seeding succeeded and the full smoke test took 0.665 seconds. The [local log](../quality/evidence/operations/ops-01.txt) and [CI job](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938/job/160623187264) confirm reproducible startup.

## Rollback baseline

On 26 December I checked `GET /v1/quotas/rollback-cp4/jobs-cp4/status` in Swagger on `meterly-test`. The response for December 2026 showed `used=8`, `limit=10`, `remaining=2` and `reached=false`. I saved it as `quota-before-rollback.json` and made a local database backup, `before-rollback-20261226-201608.dump` (13,919 bytes).

I selected the images by digest and kept the database volume. The builds differ only in documentation. All three deployments ran the requested image and passed readiness and the full smoke test.

| Step | Time (HKT) | Build | Result |
|---|---|---|---|
| 1. [Update](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51952084001) | 21:09:00 | `84a6cd6` | PASS |
| 2. [Rollback](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51953883437) | 21:24:30 | `9295cf4` | PASS |
| 3. Check the quota | 21:29:58 | `9295cf4` | 200, `configured`, 8 used, limit 10, 2 remaining, `reached=false`. Request `85c82129-1d1d-4fcf-af47-62734bbf51d9`. |
| 4. [Redeploy](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51954763779) | 21:32:12 | `84a6cd6` | PASS |
| 5. Check the quota again | 21:36:27 | `84a6cd6` | 200, `configured`, 8 used, limit 10, 2 remaining, `reached=false`. Request `1f438a2f-fe88-4535-939d-693803dc6d71`. |

## Conclusion

The candidate passed all six user stories and the rollback test. The [release assessment](../quality/report.md#release-acceptance-status) covers the backup schedule, test conditions and independent review.
