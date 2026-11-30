# Meterly — Traceability Matrix

**Owner:** Valentina Domozhakova · **Version:** CP2 design v2 · 2026-11-23 · **Status:** Verification planned

All rows are **PLAN**. Component IDs refer to [architecture](../architecture/architecture.md), operation IDs to [OpenAPI](../../api/openapi.yaml), and ACs to the existing CP1 `stories.md`. Planned test IDs are retained from CP1; file names, CI runs, actual measurements and SHA will be added after implementation. No test execution is claimed.

## Functional requirements

| Requirement | Component / diagram | Contract (operationId) | Planned test / expected evidence | Status |
|---|---|---|---|---|
| BR-001/003/004; US-001 / AC-001 | C-01/02/05; D-02/04 | createCustomer, getCustomer, createMeter, getMeter | AT-001: create and retrieve both records | PLAN |
| US-001 / AC-002–003 | C-01/02/05; D-02/04 | createMeter, getCustomer | AT-002: duplicate code; foreign-only ID denied | PLAN |
| BR-001/004; US-002 / AC-004 | C-01/03/05; D-05 | recordEvent, getUsage | AT-003: 201; correct usage; persistence | PLAN |
| US-002 / AC-005–007 | C-01/03/05; D-02/05 | recordEvent | AT-004: invalid integer, foreign-only entity, new historical event, clock-skew boundary; no writes | PLAN |
| BR-001; US-003 / AC-008–009 | C-03/05; D-05/06 | recordEvent | AT-005: identical retry, cross-month replay, payload conflict | PLAN |
| US-003 / AC-010 | C-03/05/06; D-04/05 | recordEvent | AT-006: concurrent same-ID requests; independent IDs across workspaces | PLAN |
| BR-001/002/004; US-004 / AC-011–012 | C-03/05/06; D-04 | getUsage | AT-007: reconciliation, customer/meter/month filters, empty period and historical fixture | PLAN |
| US-004 / AC-013 | C-01/03/05; D-02 | getUsage | AT-008: foreign-only customer/meter rejected; overlapping IDs scoped | PLAN |
| BR-003; US-005 / AC-014–015 | C-04/05; D-04 | setQuota, getQuota, getQuotaStatus | AT-009: create, read, update, one active policy | PLAN |
| US-005 / AC-016 | C-01/04/05; D-02/04 | setQuota | AT-010: negative/fractional/oversized limits, foreign entity, no mutation | PLAN |
| BR-003/004; US-006 / AC-017–019 | C-04/05; D-02/04 | getQuotaStatus | AT-011: below/at/above limit, zero limit, advisory snapshot | PLAN |
| US-006 / AC-020 | C-04/05; D-02/04 | getQuotaStatus | AT-012: missing policy returns not_configured and null limit fields; unknown entity 404 | PLAN |
| BR-002 | C-03; D-02 | getUsage | Independent reviewer reconciles sample totals | PLAN |
| BR-004 | C-01/02/03/04; D-02 | recordEvent, getUsage, getQuotaStatus | B-012: timed integration; target ≤30 min | PLAN |

## Non-functional requirements

| Requirement | Component / mechanism | Planned verification | Status |
|---|---|---|---|
| NFR-001 | C-01/03/04/06; D-02/04; ADR-002/003 | PERF-01: p95 and error rate at agreed load | PLAN |
| NFR-002 | C-03/05/06; D-04/05/06; ADR-002 | REL-01: 1,000 retries; 100 concurrent pairs, reconcile accepted events | PLAN |
| NFR-003 | C-01/05/06; D-02/03/04; ADR-001/002 | SEC-01: scoped access matrix, invalid keys, secret scan | PLAN |
| NFR-004 | C-05/06; D-03/04; ADR-002 | DATA-01: restart, backup age and restore drill | PLAN |
| NFR-005 | C-01/03/04; D-05/06; ADR-003 | REL-02: invalid input, conflict, dependency failure and recovery | PLAN |
| NFR-006 | C-07; D-03; ADR-001/003 | OPS-01: clean checkout, migration, seed, health and smoke | PLAN |
| NFR-007 | C-01; D-02/05/06 | OBS-01: 100 request logs, IDs/outcomes/duration, no secrets | PLAN |
| NFR-008 | C-07; ADR-001 | QA-01: CI, coverage baseline and subsequent gates | PLAN |
| NFR-009 | C-06/07; D-03; ADR-001/002 | RES-01: CPU/RAM/termination observation during PERF-01 | PLAN |

See [CP2 requirement clarifications](../architecture/architecture.md#cp2-requirement-clarifications) for proposed requirement clarifications. The call script is a preliminary integration smoke collection, not a substitute for the complete acceptance suite or NFR evidence.
