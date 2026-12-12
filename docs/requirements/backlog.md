# Meterly — MVP Backlog and Delivery Plan

**Owner:** Valentina Domozhakova  
**Version:** CP3. The original backlog is in `cp1`.
**Status:** MVP and test deployment verified. Full load, recovery and release acceptance fall under CP4.<br>
**Project format:** Individual project; all tasks are owned by Valentina Domozhakova.

**Priorities:** **Must** = required for the agreed MVP or course quality gates; **Could** = optional and not required for acceptance. Estimates are indicative **ideal working days**, not calendar deadlines.

| ID | Task and expected artifact | Priority | Estimate (days) | Owner | Requirement links | Target checkpoint |
|---|---|---|---:|---|---|---|
| B-001 | Workspace API credentials and tenant-access boundary | Must | 2 | Valentina | US-001; NFR-003, NFR-006 | CP2 |
| B-002 | Persistent customer/meter model and repeatable provisioning; public registry endpoints at CP3 | Must | 2 | Valentina | US-001; NFR-004 | CP2 foundation; CP3 public API |
| B-003 | Usage-event request/response contract and input validation | Must | 2 | Valentina | US-002; NFR-005 | CP2 |
| B-004 | Event persistence and UTC-month attribution; initial vertical slice | Must | 3 | Valentina | US-002, US-004; NFR-004 | CP2–CP3 |
| B-005 | Transactional deduplication and concurrent-retry tests | Must | 3 | Valentina | US-003; NFR-002 | CP2 slice; CP3 full acceptance |
| B-006 | Monthly usage query and accepted-event breakdown | Must | 3 | Valentina | US-004; NFR-001, NFR-003 | CP2 slice; CP3 full acceptance |
| B-007 | Create/update monthly quota for a customer and meter | Must | 2 | Valentina | US-005; NFR-003 | CP3 |
| B-008 | Quota-status query and boundary-case tests | Must | 2 | Valentina | US-006; NFR-001, NFR-005 | CP3 |
| B-009 | Docker Compose, migrations, test data and clean-start instructions | Must | 3 | Valentina | All MVP stories; NFR-004, NFR-006, NFR-009 | CP2 |
| B-010 | Architecture diagrams, ADRs, OpenAPI, initial CI and test strategy | Must | 4 | Valentina | All MVP stories; NFR-006, NFR-008 | CP2 |
| B-011 | Automated acceptance/negative tests, security checks, observability, performance test and CD to a test environment | Must | 5 | Valentina | All MVP stories; NFR-001, NFR-003, NFR-005, NFR-007, NFR-008, NFR-009 | CP3 |
| B-012 | Timed sample integration: event → usage → quota | Must | 1 | Valentina | BR-004; US-001, US-002, US-004, US-006 | CP3–CP4 |
| B-013 | Acceptance-test protocol (PSI), NFR measurements, backup/restore, rollback and release evidence | Must | 4 | Valentina | All MVP stories; NFR-001–NFR-009 | CP4 |
| B-014 | Thin demonstration UI, if useful after the API is complete | Could | 3 | Valentina | US-004, US-006 | After core MVP |

## Delivery sequence

- **CP1 — Requirements.** The baseline is in tag `cp1`.
- **CP2 — Architecture and skeleton.** Delivered the architecture, API contract and working ingestion, retry and usage with seeded data. See the [CP2 record](../../README.md#cp2-submission-record).
- **CP3 — MVP and quality.** Registry APIs and quotas are implemented. The automated checks and test deployment passed. The [quality report](../quality/report.md) records the unfinished measurement work in B-011. See the [demo](../defense/cp3.md) for both MVP flows.
- **CP4 — Release readiness.** Finish B-012 and B-013, including the timed sample, load and recovery measurements, rollback and the release package. B-014 is optional.
