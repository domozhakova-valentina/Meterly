# CP4 quality report

Valentina Domozhakova · 26 December 2026 · Release candidate `84a6cd6`

## Version and test environment

I ran the load, access and recovery checks on 22 December with the [CP3 image](evidence/performance/image.txt) from [`3e7d762`](evidence/performance/image-revision.txt). The [main CI run](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552) published that image. The [CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552/artifacts/16627904777) contains the test and scan reports.

The later builds used the same application code, Python dependencies and migrations. I [updated the Dockerfile](#security-update) to fix the Alpine packages. The performance figures below apply to the original image.

| Check | Time on 22 December 2026 (HKT) | Setup |
|---|---|---|
| API and recovery | 10:31 | [Project `meterly-cp4-a2b9509b`](evidence/operations/environment.json), PostgreSQL 17.7, port 18021 |
| Load and resource use | 10:39:51–10:49:51 | Project `meterly-perf-93f049ab`, [k6 2.4.0](evidence/performance/k6-version.txt), port 18010 |

I used Windows and Docker Desktop with a [Linux engine](evidence/performance/docker-host.txt), 18 logical CPUs, 8,069,496,832 bytes of memory and Compose 5.5.1. The [requirements](../requirements/nfr.md) specify a Linux host with 2 CPUs and 4 GiB of RAM. I applied those limits to the two containers.

## Performance and resources

The [test data](evidence/performance/fixture-counts.txt) covered 100 workspaces, 1,000 customers, 200 meters, 2,000 quotas and 100,000 events. After a two-minute warm-up, k6 sent requests for ten minutes at 10 requests per second. It completed 6,002 requests, including two extra requests at the end of the run. Every write returned 201 and every read returned 200.

| Operation | Requests | p95 target | Measured p95 |
|---|---:|---:|---:|
| Record an event | 3,001 | ≤500 ms | 62.48 ms |
| Read usage | 1,801 | ≤300 ms | 49.66 ms |
| Check quota status | 1,200 | ≤300 ms | 52.19 ms |

The HTTP 5xx rate was 0% against a target below 1%. There were no transport errors or dropped iterations.

| Container | CPU limit | Peak CPU | Memory limit | Peak memory |
|---|---:|---:|---:|---:|
| API | 1 vCPU | 87.18% | 1,024 MiB | 90.93 MiB |
| PostgreSQL | 1 vCPU | 20.43% | 3,072 MiB | 122.80 MiB |
| Combined | 2 vCPU | 97.00% | 4,096 MiB | 209.43 MiB |

Docker reports 100% CPU for one fully used logical CPU. I added the two readings in each of 87 samples to find the combined peaks. The API and database peaked at different times. Neither container ran out of memory.

All k6 thresholds passed. The summary script stopped after the test because a function call omitted the project name. I fixed the call and rebuilt the [summary](evidence/performance/results.json) from the saved metrics and samples. The original exit code was unavailable.

[k6 output](evidence/performance/k6-summary.txt.gz) · [Raw metrics](evidence/performance/metrics.jsonl.gz) · [Docker samples](evidence/performance/resources.jsonl) · [Limits](evidence/performance/resource-limits.json) · [Container status](evidence/performance/container-outcomes.txt) · [Out-of-memory events](evidence/performance/oom-events.jsonl)

## Non-functional requirements

| Requirement | What happened | Result |
|---|---|---|
| NFR-001 · Response time | All three [response times](#performance-and-resources) and the error rate met their targets. | PASS on Docker Desktop |
| NFR-002 · Retries | After 1,000 retries and 100 concurrent pairs, the [API report](evidence/operations/rel-01.json) and [PostgreSQL](evidence/operations/db-reconciliation.txt) both showed 1,000 unique events and 1,000 units. | PASS |
| NFR-003 · Isolation | Nine [requests for another workspace's data](evidence/operations/sec-01.json) returned 404. All 18 requests with missing or invalid keys returned 401. Shared IDs gave totals of 3 and 7 in the two workspaces. Gitleaks found no secrets. | PASS |
| NFR-004 · Recovery | A [restart](evidence/operations/restart.json) preserved 1,000 events and the quota. The [restore](evidence/operations/data-01.json) took 2.782 s against a 600 s target. All five tables matched by row count and checksum, including 1,006 events and five quotas. The snapshot was 3.78 s old. | PASS for restart and restore |
| NFR-005 · Failures | [Seven invalid requests](evidence/operations/rel-02-invalid.json) left usage and quota intact. During a [database outage](evidence/operations/rel-02-outage.json), `/health` returned 200 and `/ready` and usage returned 503. The original total was available after restart. | PASS |
| NFR-006 · Startup | [A fresh clone and CI](../acceptance/psi.md#operational-acceptance) passed startup, migrations, seed and smoke checks. | PASS for automated startup |
| NFR-007 · Logs | All [100 requests](evidence/operations/obs-01.json) had matching IDs, status and duration. The API returned 200 for 50 requests and 401 for the other 50. Durations ranged from 1.158 to 19.458 ms. Neither demo key appeared in the logs. | PASS |
| NFR-008 · Code quality | [Tests, coverage and scans](#automated-quality-checks) met the thresholds. | PASS |
| NFR-009 · Resources | The [measured peaks](#performance-and-resources) stayed within the container limits. | PASS on Docker Desktop |

## Automated quality checks

I ran the local suite on 22 December with Python 3.12.12, pytest 9.2.0 and PostgreSQL 17.7. The [JUnit report](evidence/local-quality/junit.xml) shows 85 tests passed in 61.29 seconds, with zero failures or skips. The [changelog](../../CHANGELOG.md#known-limitations-and-warnings) lists the two local warnings.

| Check | Result | Target |
|---|---|---|
| [Application line coverage](evidence/local-quality/coverage.json) | 621 of 662 lines (93.81%) | ≥70% |
| [Business logic coverage](evidence/local-quality/coverage.json) | 116 of 118 service lines (98.31%) | ≥80% |
| [Ruff and mypy](evidence/local-quality/checks.txt) | No formatting, lint or type errors across 37 source files | Zero errors |
| [Complexity](evidence/local-quality/checks.txt) | No function scored above 15 | Review scores above 15 |

The [candidate CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938) also checked the OpenAPI contract, built the package and image, and tested startup and persistence in Compose. Bandit, Trivy and Gitleaks passed their checks.

## Security update

On 22 December, the [branch](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968315754) and [pull request](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968548884) builds failed the image scan. Trivy 0.77.0 found five high-severity issues in Alpine packages. The Python dependency scan passed.

| Finding | Packages | Previous installed version | Updated version |
|---|---|---|---|
| CVE-2026-124747 | busybox, busybox-binsh, ssl_client | 1.38.0-r9 | 1.38.0-r13 |
| CVE-2026-137717 | krb5-libs | 1.22.3-r0 | 1.22.5-r0 |
| CVE-2026-119586 | sqlite-libs | 3.54.1-r0 | 3.54.1-r1 |

I updated the [Dockerfile](../../Dockerfile) to pin a newer Python 3.12.16 image on Alpine 3.25 and install the fixed packages. The repeat scan found zero high or critical issues. The patched image passed migrations, repeated seeding, both smoke tests, restart and database outage checks on port 18022.

[Original scan](evidence/security/baseline-scan.json.gz) · [Repeat scan](evidence/security/patched-scan.json.gz) · [Smoke log](evidence/security/patched-smoke.txt) · [PR artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968548884/artifacts/17510075929)

## Candidate deployment

| Source commit | Published image | First deployment on 26 December 2026 |
|---|---|---|
| `9295cf477d6d3ec5e9e97008a7e4553ed92a18cd` | `sha256:70bd2a5558329f97369950e83c24d172eb814ca94a16ada3791e81cfc50d087e` | [CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206) · [Reports](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206/artifacts/17511446109) · [Deploy at 19:46 HKT](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51943056174) |
| `84a6cd6c1dce7bce81202ab5993697d67f56ecbc` | `sha256:33d50cb3d92fda85c5cb3422fff417db6ee8acfa35031dec16ea685275264739` | [CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/51951162938) · [Deploy at 21:09 HKT](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51952084001) |

Both images passed readiness and full smoke checks on `meterly-test`. The [rollback protocol](../acceptance/psi.md#rollback-baseline) records the switch back to `9295cf4` and the return to `84a6cd6`.

## Release acceptance status

The candidate passed CI, deployment and rollback. All [12 functional cases](../acceptance/psi.md#acceptance-cases-and-results) passed. The tests found no blocking defect in the application.

| Acceptance check | Evidence available on 26 December |
|---|---|
| Independent review of startup, usage totals and integration time (NFR-006, BR-002, BR-004) | The automated runs passed. A separate review by another person is unconfirmed. |
| Backup schedule (NFR-004) | The restore test covered one snapshot. The daily backup schedule is unverified. |
| Test conditions (NFR-001, NFR-004, NFR-009, R-05) | I used Docker Desktop, a 60-second clock allowance and the recovery targets in the requirements. Supervisor approval is unconfirmed. |
