# Meterly non-functional requirements

Owner: Valentina Domozhakova. Version: CP4. The initial requirements are preserved in `cp1`.

The [quality report](../quality/report.md) records actual measurements. The [traceability matrix](traceability.md) links each requirement to the architecture and its tests.

## Performance test conditions

The reference environment is a Linux host with 2 vCPU and 4 GiB RAM. The dataset has 100 workspaces, 10 customers and 2 meters per workspace, with 50 initial events per customer-meter pair (100,000 events). The run consists of two minutes of warm-up and ten minutes at 10 requests/s. The mix is 50% event ingestion, 30% usage reads and 20% quota status reads.

## Requirements register

| ID | Requirement | Target | Verification and links |
|---|---|---|---|
| NFR-001 | API response time | p95 ≤500 ms for successful ingestion, ≤300 ms for usage and quota reads; HTTP 5xx <1% | PERF-01 at the stated load; BR-001/003, US-002/004/006 |
| NFR-002 | Safe retries | One counted contribution per workspace/event ID in 1,000 repeated submissions and 100 concurrent same-ID pairs; zero lost acknowledged unique events | REL-01, reconcile IDs, counts and quantities with PostgreSQL; BR-001, US-002/003 |
| NFR-003 | Tenant isolation and credentials | Zero unauthorized reads or writes in the access matrix, consistent rejection of missing or invalid API keys, zero keys in logs or repository | SEC-01, two workspaces with overlapping IDs, negative tests and secret scan; BR-001/003, US-001–006 |
| NFR-004 | Durability and recovery | 100% of acknowledged records preserved after restart, restore within 10 min with zero records missing from the backup. Recovery point objective (RPO) ≤24 h with successful daily backups outside the database volume. | DATA-01, 1,000-event fixture, restart, backup freshness and checksum comparison; BR-001/002, US-001/004/005 |
| NFR-005 | Failure handling | 100% of documented invalid inputs return the expected 4xx with no data change. Database outage returns a documented failure without false success. | REL-02, validation and dependency outage; BR-001/003, US-002/003/005/006 |
| NFR-006 | Reproducible startup | Independent reviewer starts service from a clean checkout without code changes. Containers become healthy, migrations, seed and smoke pass. | OPS-01, README and Compose; BR-004, US-001–006 |
| NFR-007 | Observability | 100/100 sampled requests have a request ID, outcome and duration in structured logs; zero raw keys in logs | OBS-01, success and error requests; BR-001/002, US-002/004/006 |
| NFR-008 | Code quality | Zero formatter/linter errors, all mandatory tests pass, application line coverage ≥70%, business logic ≥80%. Review or refactor functions with complexity >15. | QA-01, CI types, builds, tests, coverage, contract and security scans; BR-001/003, US-001–006 |
| NFR-009 | Resource budget | API and database fit within 2 vCPU/4 GiB with zero out-of-memory terminations during PERF-01 | RES-01, sample CPU and memory during load; BR-004, US-002/004/006 |

The local deployment uses workspace API keys and a localhost network boundary. See [architecture](../architecture/architecture.md#7-security-and-failure-handling) and the [runbook](../operations/runbook.md) for operational constraints. The benchmark and backup agreement and the actual evidence status are recorded in the quality report.
