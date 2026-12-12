# CP3 quality report

Owner: Valentina Domozhakova. Status: CP3 evidence for the verified MVP build.

## Build and test runs

| Item | Recorded value |
|---|---|
| Meterly source | `46f8d11cb65bafc54bb762cdf8f92c0d1ff7b87d` on `main` |
| Published image | `ghcr.io/domozhakova-valentina/meterly@sha256:cf2778273ce0083cbfa5de03967e7a3fbb7db9e01389ca72147611817437587d` |
| CI | [GitHub Actions run](https://github.com/domozhakova-valentina/Meterly/actions/runs/48991396858) and [quality reports](https://github.com/domozhakova-valentina/Meterly/actions/runs/48991396858/artifacts/16623987710) |
| CI environment | Ubuntu 24.04, Python 3.12.12, PostgreSQL 17.7, uv 0.9.13 |
| Test deployment | [Deploy run](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/48998610696) and [deployment report](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/48998610696/artifacts/16627182075). The deployment repository is private. |
| Test environment | `meterly-test` in Docker Desktop on a Windows self-hosted runner. The API image uses Python 3.12.16 on Alpine 3.25. PostgreSQL runs in a separate 17.7 container. |
| Date | CI and publication on 12 December 2026 UTC. Test deployment passed at 00:37 on 13 December 2026 Hong Kong time (16:37 UTC on 12 December). |

The CI job tested and scanned the image before publishing it. The deployment job reported the same digest for the requested and running image. Both `/ready` and the full HTTP smoke test passed.

## Results

| Check | Required result | Observed result and evidence |
|---|---|---|
| Format, lint and types | Ruff and Mypy pass | Passed in the CI job. |
| Code complexity | Review any function above 15 | A local Ruff `C901` check found no functions above 15 in the application, scripts or migrations. |
| Automated tests | All required tests pass | **85 passed**, with zero failures, errors or skips. `junit.xml` records the cases. |
| Application line coverage | At least 70% | **93.81%** (621 of 662 lines). |
| Service line coverage | At least 80% | **98.31%** (116 of 118 lines). |
| OpenAPI | The specification is valid and the running API agrees with it | Passed. See `openapi-validation.txt`, the contract test and the API response tests. |
| Build | Python package and Docker image build | Both passed. See `dist/`, `image-build.log` and `published-image.txt`. |
| Container checks | Migrations, demo data, HTTP smoke, restart and database outage | Passed in the isolated Compose check. The deployment job also passed the full smoke test on `meterly-test`. |
| Python source analysis | No blocking Bandit findings | Zero findings at the configured high severity, and zero scan errors in `bandit.json`. |
| Dependencies and image | No blocking Trivy findings | Zero HIGH or CRITICAL findings. Trivy checked 49 locked dependencies, 38 OS packages and 52 Python distributions in the image. See both Trivy JSON reports. |
| Secret scan | No detected leaks in Git history | Gitleaks reported zero findings in `gitleaks.json`. |

Coverage measures the `meterly` package under `src/meterly`. The service threshold applies to `src/meterly/services`. The workflow applies no extra coverage exclusions. Branch coverage is recorded separately (77 of 92 branches for the application and 29 of 30 for the services). The raw line and branch figures are in `coverage.json`. [Coverage gate script](../../scripts/check_coverage.py)

The tests cover customer and meter registration, workspace isolation, event retries and conflicts, UTC month limits, exact usage totals, and quota status before, at and above a limit. They also cover invalid input, missing resources, lost commit responses and database outages. [Stories and test mapping](../requirements/traceability.md) · [Acceptance procedure and trial](../acceptance/psi.md)

For the commands, see [test strategy](test-strategy.md) and the [CI checks](../../.github/workflows/quality.yml). The CI artifact contains JUnit, coverage JSON/XML/HTML, the build log, validation output and scanner reports. Both GitHub artifacts currently expire on 12 March 2027 UTC.

## NFR evidence and CP4 checks

| Requirement | CP3 evidence | Next check |
|---|---|---|
| NFR-001 · Response times | API smoke passed. The agreed load and p95 thresholds have not been measured. | Run the full workload on the documented Linux test setup. Record p95 for ingestion, usage and quota status separately and the HTTP 5xx rate. |
| NFR-002 · Safe retry | The replay, conflict and concurrent same-ID tests passed. | Run the 1,000 retries and 100 concurrent request pairs. Reconcile successful unique IDs and totals with PostgreSQL. |
| NFR-003 · Workspace isolation | Registry, event, usage and quota access tests passed. Git history and image scans passed. | Run the complete API access matrix with two workspaces and repeat the scans on the release candidate. |
| NFR-004 · Persistence and recovery | The Compose check confirmed that acknowledged usage survived a restart. | Back up a 1,000-event fixture and quota records, restore into a new volume, check counts and checksums, and record restore time and backup age. |
| NFR-005 · Failure handling | CI passed validation, not-found, timeout, commit uncertainty and database-outage cases. | Repeat the relevant failure checks on the release candidate and link the results from the final protocol. |
| NFR-006 · Reproducible setup | A GitHub runner built and checked a fresh Compose stack. The deploy runner started the published image. | Have a reviewer start the release candidate using the README and record the result. |
| NFR-007 · Request logs | The 100-request test passed. It checked request IDs, status, duration and absence of demo keys in logs. | Save request, error and latency summaries from the test environment for the operations guide. |
| NFR-008 · Code and test quality | Hosted formatting, linting, typing, builds, tests, coverage and scans passed. | Repeat the checks for the tagged candidate and report any defects or approved exceptions. |
| NFR-009 · CPU and memory | Smoke passed. CPU and peak memory under the agreed load have not been measured. | Measure API and database usage during the NFR-001 run in the proposed 2 vCPU / 4 GiB environment and check for OOM exits. |

Use [the NFR register](../requirements/nfr.md) for the exact thresholds and workload. The CP2 baseline is available in [its original results](cp2-results.json).
