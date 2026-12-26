# CP4 quality report

Owner: Valentina Domozhakova. Date: 26 December 2026. Version: CP4 verification record.

## Version and test environment

| Item | Value |
|---|---|
| Tested application source | `3e7d762ee232196fe0fda0509147343469144216` (`cp3`), verified from the [OCI image revision](evidence/performance/image-revision.txt) |
| API image | [Image digest](evidence/performance/image.txt) |
| Hosted checks | [Successful main run, 12 December](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552), [artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552/artifacts/16627904777), [tag CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/49004588268) |
| CP4 functional and recovery checks | 22 December 2026, 10:31 HKT, Docker Compose project `meterly-cp4-a2b9509b`, PostgreSQL 17.7, [run details](evidence/operations/environment.json) |
| CP4 load measurement | 22 December 2026, 10:39:51–10:49:51 HKT, project `meterly-perf-93f049ab`, k6 2.4.0, [versions](evidence/performance/k6-version.txt) |
| Host | Windows with Docker Desktop Linux engine, 18 logical CPUs and 8,069,496,832 bytes of engine memory, Compose 5.5.1 ([host record](evidence/performance/docker-host.txt)) |

The benchmark used the specified total container budget of 2 vCPU and 4 GiB. The original reference environment is a Linux host with that budget. Docker Desktop uses a larger Linux engine with limits applied to the API and DB containers. The measurements apply to this test setup.

CP4 adds verification scripts and documents. The application, requirements lockfile and migrations are the same as the tested source commit. The following results identify the version on which each check ran.

## Performance and resources

PERF-01 and RES-01 use a fixture of 100 workspaces, 1,000 customers, 200 meters, 2,000 quotas and 100,000 events. The warm-up lasted two minutes. The measured run lasted ten minutes with a target of 10 requests/s.

| Metric | Target | Result | Status |
|---|---:|---:|---|
| Event ingestion p95 | ≤500 ms | 62.48 ms | PASS |
| Usage read p95 | ≤300 ms | 49.66 ms | PASS |
| Quota status p95 | ≤300 ms | 52.19 ms | PASS |
| HTTP 5xx | <1% | 0/6,002 (0%) | PASS |
| Transport errors and dropped iterations | 0 | 0 | PASS |
| Combined peak memory | ≤4,096 MiB | 209.43 MiB | PASS |
| Combined sampled peak CPU | 2 vCPU budget | 97.00% of one logical CPU | PASS |
| OOM terminations | 0 | 0 | PASS |

The run completed 3,001 ingestion requests, 1,801 usage reads and 1,200 quota reads. All returned their expected status (201 for ingestion, 200 for reads). k6 scheduled two extra requests at the duration boundary. The achieved rate was 10.0039 requests/s.

| Container | CPU limit | Peak CPU | Memory limit | Peak memory |
|---|---:|---:|---:|---:|
| API | 1 vCPU | 87.18% | 1,024 MiB | 90.93 MiB |
| PostgreSQL | 1 vCPU | 20.43% | 3,072 MiB | 122.80 MiB |
| Combined | 2 vCPU | 97.00% | 4,096 MiB | 209.43 MiB |

Docker reports 100% CPU as approximately one fully used logical CPU. The combined peaks were calculated by adding the two readings within each of 87 samples. The individual maxima can occur at different times.

All k6 thresholds passed. The report generator stopped after the run because of a missing function argument. The issue was corrected, and the JSON report was rebuilt from the original metric stream and resource samples. The process exit code was lost during the reporting error. The saved k6 threshold results contain the successful outcome.

Evidence: [summary](evidence/performance/results.json) and [k6 console output](evidence/performance/k6-summary.txt.gz), [raw k6 metrics](evidence/performance/metrics.jsonl.gz), [Docker samples](evidence/performance/resources.jsonl), [limits](evidence/performance/resource-limits.json), [container outcome](evidence/performance/container-outcomes.txt) and [OOM events](evidence/performance/oom-events.jsonl).

## Non-functional requirements

| ID | Target | Measurement and evidence | Status |
|---|---|---|---|
| NFR-001 Performance | p95 and HTTP 5xx thresholds | All thresholds met. [PERF-01](evidence/performance/results.json) | PASS on recorded setup |
| NFR-002 Idempotency | 1,000 retries, 100 concurrent pairs, zero duplicate or lost contributions | All requests passed. 1,000 unique events contributed 1,000 units, confirmed by [API report](evidence/operations/rel-01.json) and [PostgreSQL count and sum](evidence/operations/db-reconciliation.txt). | PASS |
| NFR-003 Isolation and credentials | Zero unauthorized accesses or exposed keys | Nine foreign-resource cases returned 404. Eighteen missing/invalid-key cases returned 401. Shared identifiers showed independent usage of 3 and 7. [SEC-01](evidence/operations/sec-01.json). The 100-request log check found no demo key. Hosted secret scan and local Gitleaks scans of documentation and scripts passed. | PASS on tested build |
| NFR-004 Durability and recovery | Preserve 1,000 acknowledged events on restart, restore snapshot within 600 s with no missing records, RPO ≤24 h with daily backups | Restart preserved 1,000 fixture events and the quota. Backup contained 1,006 total events and five quotas. Restore took 2.782 s. Counts and checksums matched across all five tables. Snapshot age at verification was 3.78 s. [Restart](evidence/operations/restart.json), [DATA-01](evidence/operations/data-01.json). Daily backup history is unavailable. | PASS restart/restore; RPO not verified |
| NFR-005 Failure handling | Invalid requests return 4xx without changing data; outage returns a documented failure | Seven invalid inputs left usage and quota unchanged. During a DB outage health returned 200, readiness and usage returned 503. The original usage was available after recovery. [Invalid inputs](evidence/operations/rel-02-invalid.json), [outage](evidence/operations/rel-02-outage.json). CI also covered uncertain commits. | PASS |
| NFR-006 Reproducibility | Independent startup from the documented configuration | Hosted Compose startup, migrations, seed and smoke passed. The fresh CP4 project passed the same operations. [Smoke log](evidence/operations/smoke.txt). Independent reviewer sign-off is absent. | PASS automated; independent check BLOCKED |
| NFR-007 Observability | 100 of 100 requests have request ID, outcome and duration; no raw keys | All 100 request IDs matched structured logs. The sample had 50 HTTP 200 and 50 HTTP 401 responses. Durations were 1.158–19.458 ms; no demo key appeared in the container log. [OBS-01](evidence/operations/obs-01.json) | PASS |
| NFR-008 Code quality | All tests pass, line coverage ≥70% application and ≥80% services, checks and scans pass | 85/85 local tests passed and both coverage thresholds were met. [Local test evidence](evidence/local-quality/junit.xml). The [candidate CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206) passed all quality gates after the [security update](#security-update). | PASS |
| NFR-009 Resource budget | 2 vCPU/4 GiB, zero OOM | Containers used the stated limits, combined peaks 97% CPU and 209.43 MiB RAM, zero OOM. [RES-01](evidence/performance/results.json) | PASS on recorded setup |

## Automated quality checks

The hosted CI of the tested SHA passed formatting, lint, types, tests, coverage, contract validation, package and container builds, Compose smoke and persistence, Bandit, Trivy dependency/image scans and Gitleaks. The [main run artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552/artifacts/16627904777) contains the reports. The [tag run artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49004588268/artifacts/16630050491) expires on 12 March 2027.

The local suite was repeated on 22 December 2026 with Python 3.12.12, pytest 9.2.0 and a separate PostgreSQL 17.7 container.

| Check | Result | Evidence |
|---|---|---|
| Tests | 85 passed, 0 failed, 0 skipped (61.26 s) | [JUnit](evidence/local-quality/junit.xml) |
| Application line coverage | 621/662 = 93.81% (minimum 70%) | [Coverage JSON](evidence/local-quality/coverage.json) |
| Service line coverage | 116/118 = 98.31% (minimum 80%) | [Coverage JSON](evidence/local-quality/coverage.json) |
| Ruff format and lint, complexity | 0 issues, no function above complexity 15 | [Local checks](evidence/local-quality/checks.txt) |
| Mypy | 0 issues in 37 source files | [Local checks](evidence/local-quality/checks.txt) |
| OpenAPI runtime contract | Covered by the passing contract and response tests | [JUnit](evidence/local-quality/junit.xml) |

The two local test warnings were a Starlette test-client deprecation warning and a pytest cache permission warning. They did not cause any failures. The previously published image passed the configured high-severity Bandit, high/critical Trivy and secret-scan gates.

## Security update

On 22 December 2026, the CP4 [branch CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968315754) and [PR CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968548884) failed at the container image scan. A local run with the same Trivy 0.77.0 scanner and current vulnerability database reproduced five HIGH findings. All were Alpine system packages. The Python package scan returned zero findings.

| Finding | Packages | Previous installed version | Updated version |
|---|---|---|---|
| CVE-2026-124747 | busybox, busybox-binsh, ssl_client | 1.38.0-r9 | 1.38.0-r13 |
| CVE-2026-137717 | krb5-libs | 1.22.3-r0 | 1.22.5-r0 |
| CVE-2026-119586 | sqlite-libs | 3.54.1-r0 | 3.54.1-r1 |

The [Dockerfile](../../Dockerfile) pins a newer official Python 3.12.16/Alpine 3.25 image digest and installs the listed security package versions from the Alpine 3.25 repository. The same HIGH/CRITICAL Trivy check returned exit code 0, with zero findings in the patched local image. The application code and the Python dependency lockfile did not change. The earlier performance and recovery measurements refer to the image identified above.

The patched image also passed migrations, repeated seeding, both smoke scenarios, restart persistence and database outage handling in an isolated Compose project on port 18022.

Evidence: [baseline Trivy report](evidence/security/baseline-scan.json.gz), [patched Trivy report](evidence/security/patched-scan.json.gz), [patched image smoke log](evidence/security/patched-smoke.txt). The [PR CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/50968548884/artifacts/17510075929) contains the original GitHub report. The CI log now prints the affected package, installed version, fixed version and CVE for any future image findings.

## Candidate deployment

The [candidate CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206) built and published the image from `9295cf477d6d3ec5e9e97008a7e4553ed92a18cd` on 22 December. The [CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206/artifacts/17511446109) contains the test and scan reports.

On 26 December 2026, the [deployment job](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51943056174) reported success on `meterly-test` at 19:46 HKT. The requested and running images matched. Readiness and the full HTTP smoke test passed.

| Image | Digest |
|---|---|
| Requested and running | `sha256:70bd2a5558329f97369950e83c24d172eb814ca94a16ada3791e81cfc50d087e` |
| Previous image reported by the job | `sha256:cf2778273ce0083cbfa5de03967e7a3fbb7db9e01389ca72147611817437587d` |

## Release acceptance status

The [PSI](../acceptance/psi.md) records the functional acceptance results. The tested application passed the recorded functional, load and recovery checks. The release package itself has the following evidence status.

| Check | Status |
|---|---|
| CI, security scans and deployment of `9295cf4` | PASS. [Candidate delivery](#candidate-deployment) |
| Independent startup and manual integration by reviewer | BLOCKED — reviewer record absent |
| Confirmation of the 60-second clock allowance, recovery targets and Desktop benchmark environment | BLOCKED — supervisor record absent |
| Daily backup history | BLOCKED — history absent |
| Rollback to a previous image and redeployment | [Initial quota and backup record](../acceptance/psi.md#rollback-baseline). No rollback run recorded. |
| CI/CD for the final CP4 submission SHA | BLOCKED — CP4 submission SHA and pipeline record absent |

The current record establishes the measured behavior of the tested image. A complete release acceptance decision requires the release records above.

All local evidence linked here is from synthetic fixtures. Local passwords, key files and database dumps are kept out of Git. The [requirements register](../requirements/nfr.md) defines the targets and the [test strategy](test-strategy.md) lists the reproducible commands.
