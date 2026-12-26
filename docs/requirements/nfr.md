# Meterly non-functional requirements

Valentina Domozhakova · CP4 · [Test results](../quality/report.md) · [Test mapping](traceability.md)

## Performance test conditions

The reference host runs Linux with 2 virtual CPUs and 4 GiB of RAM. The dataset has 100 workspaces, 10 customers and 2 meters per workspace, with 50 initial events per customer-meter pair (100,000 events). The run consists of two minutes of warm-up and ten minutes at 10 requests/s. Each second the client sends five events, reads usage three times and checks two quotas. The 95th percentile (p95) is the response time that 95% of successful requests meet or beat.

## Targets

| ID | Requirement | Target | Verification and links |
|---|---|---|---|
| NFR-001 | API response time | p95 ≤500 ms for event writes and ≤300 ms for usage and quota reads. Fewer than 1% of requests return 5xx. | PERF-01 at the stated load · BR-001/003 · US-002/004/006 |
| NFR-002 | Safe retries | Each accepted ID counts once per workspace, including after 1,000 retries and 100 concurrent pairs. All accepted events appear in the report. | REL-01, reconcile IDs, counts and quantities with PostgreSQL · BR-001 · US-002/003 |
| NFR-003 | Tenant isolation and credentials | All unauthorized reads and writes fail. Missing or invalid keys return 401. Logs and Git contain no private keys. | SEC-01, two workspaces with overlapping IDs, negative tests and secret scan · BR-001/003 · US-001–006 |
| NFR-004 | Durability and recovery | All accepted records survive a restart. Restore every backed-up row within 10 minutes. With daily backups outside the volume, at most 24 hours of writes can be lost. | DATA-01, 1,000-event fixture, restart, backup freshness and checksum comparison · BR-001/002 · US-001/004/005 |
| NFR-005 | Failure handling | Every invalid input returns the expected 4xx and leaves the data intact. During a database outage, dependent requests return 503. | REL-02, validation and dependency outage · BR-001/003 · US-002/003/005/006 |
| NFR-006 | Reproducible startup | An independent reviewer starts the service from a clean checkout without editing the source. Both containers become healthy, migrations and seeding succeed and the smoke test passes. | OPS-01, README and Compose · BR-004 · US-001–006 |
| NFR-007 | Observability | All 100 sampled requests have an ID, status and duration in the logs. The logs contain no raw keys. | OBS-01, success and error requests · BR-001/002 · US-002/004/006 |
| NFR-008 | Code quality | All required tests pass. Formatting and lint checks report no errors. Line coverage reaches 70% for the application and 80% for business logic. Review functions with complexity above 15. | QA-01, CI types, builds, tests, coverage, contract and security scans · BR-001/003 · US-001–006 |
| NFR-009 | Resource budget | The API and database share 2 CPUs and 4 GiB of RAM. Neither runs out of memory during PERF-01. | RES-01, sample CPU and memory during load · BR-004 · US-002/004/006 |
