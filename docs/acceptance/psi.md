# CP3 draft acceptance test procedure

Owner: Valentina Domozhakova. Status: draft with a completed trial on the test stack.

## Trial details

| Item | Value |
|---|---|
| Source commit | `46f8d11cb65bafc54bb762cdf8f92c0d1ff7b87d` |
| API image | `ghcr.io/domozhakova-valentina/meterly@sha256:cf2778273ce0083cbfa5de03967e7a3fbb7db9e01389ca72147611817437587d` |
| Environment | Windows self-hosted runner, Docker Compose project `meterly-test`, PostgreSQL 17.7 and API at `http://127.0.0.1:8000` |
| Operator and time | Valentina Domozhakova started the deployment workflow. The script ran at 00:37 Hong Kong time on 13 December 2026. |
| Evidence | [CI test reports](https://github.com/domozhakova-valentina/Meterly/actions/runs/48991396858/artifacts/16623987710) and [test deployment report](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/48998610696/artifacts/16627182075) |

## Preparation

1. Use a test stack with the matching image and migration. Follow [local setup](../../README.md#run-locally) or [test deployment](../../deploy/cd-plan.md). Check that `/health` returns `ok` and `/ready` returns `ready`.
2. Seed workspaces A and B. Each has its own demo key and both include the pair `c1` / `requests`. Use the key for the workspace in each test. Keep the keys in the ignored local demo key file.
3. Use fresh IDs for manual checks and timestamps from the current UTC month. Use the fixed clock and fixture data in pytest for tests that cross a month boundary. Each automated database case uses its own schema. The full smoke script creates a fresh customer and meter each time. Use a disposable stack when a clean database is needed for another run.

## Acceptance scenarios

Use the paths and response formats in the [API guide](../api/api.md). The [traceability matrix](../requirements/traceability.md) lists the automated tests for each scenario.

| ID and requirements | Steps and test data | Expected result |
|---|---|---|
| AT-001 · US-001, AC-001, NFR-004/006 | 1. With key A, create a fresh customer and a meter with unit `request`. 2. Read both records. | Both creates return `201`. Each read returns `200` and the submitted fields. |
| AT-002 · US-001, AC-002–003, NFR-003 | 1. Repeat the meter creation in A. 2. Use key B to read a customer that exists only in A. 3. Read an ID known to exist in both workspaces. | The duplicate returns `409` and leaves the meter unchanged. The foreign-only ID returns `404`. The shared ID returns B's own record. |
| AT-003 · US-002, AC-004, NFR-004 | 1. Read usage for an empty pair. 2. Submit `e1` with quantity `3` and a valid UTC timestamp. 3. Read usage again. | The event returns `201`. The total becomes `3` and the breakdown contains one event. |
| AT-004 · US-002, AC-005–007, NFR-003/005 | 1. Submit separate events with quantity `0` or `-1`. 2. Try an ID for a customer or meter that exists only in the other workspace. 3. With a fixed clock, try a new event from the previous month or more than 60 seconds ahead. | Invalid values or timestamps return `422`. The foreign-only ID returns `404`. No rejected event changes usage. |
| AT-005 · US-003, AC-008–009, NFR-002 | 1. Replay accepted event `e1` five times with the same fields. 2. Use `e1` again with quantity `4` instead of `3`. 3. Read usage. | The identical replays return `200` and the changed payload returns `409`. One event contributes `3`. |
| AT-006 · US-003, AC-010, NFR-002 | 1. Send two concurrent requests with the same fresh ID and identical payload in one workspace. 2. Check the stored events and total. | Results are `201` and `200` in either order. The event contributes exactly once. |
| AT-007 · US-004, AC-011–012, NFR-001 | 1. Store two matching events with quantities `3` and `2`, plus fixtures for other customers, meters or months. 2. Query the matching month and then an empty period. | The matching usage is `5` with two ordered contributions. Other pairs and periods are excluded. The empty period returns `0` and an empty list. |
| AT-008 · US-004, AC-013, NFR-003 | 1. Use key B to read usage for a pair that exists only in A. 2. Read a pair that exists in both workspaces with different totals. | The foreign-only pair returns `404`. The shared pair displays only B's total and events. |
| AT-009 · US-005, AC-014–015, NFR-003/006 | 1. Set the limit to `10` and read it. 2. Update it to `20` and read quota status. | Both writes return `200`. The following reads return the current limit, first `10` and then `20`. The pair has one active limit. |
| AT-010 · US-005, AC-016, NFR-003/005 | 1. Try to replace limit `10` with `-1` or `1.5`. 2. Try to change a quota for a pair that exists only in the other workspace. 3. Read the valid quota again. | Invalid limits return `422` and the foreign-only pair returns `404`. The original limit remains `10`. |
| AT-011 · US-006, AC-017–019, NFR-001/005 | 1. With a limit of `10`, record usage amounts that bring the total to `8`, `10` and `13`. Read status at each point. 2. Check a fresh pair with a limit of `0`. | Remaining usage is `2`, `0`, then `0`. `reached` is `false`, `true`, then `true`. At a limit of `0`, it is `true` even with zero usage. |
| AT-012 · US-006, AC-020, NFR-005 | 1. Record an event for a pair with an unset quota. 2. Read status. | Returns `200` and `not_configured` with the actual usage and UTC period. `limit`, `remaining` and `reached` are `null`. |

## Trial protocol

The deployment workflow ran `python scripts/smoke_api.py --full` against the published image.

| Trial check | Observed result | Status |
|---|---|---|
| Readiness and demo context | Readiness passed. The script registered and read a fresh customer and meter. | PASS |
| Record, retry and conflict | Quantity `8` was accepted once. The replay left usage unchanged. A changed quantity with the same ID returned `409`. | PASS |
| Invalid input and access | An event with quantity `0` returned `422`. A usage request without a key returned `401`. | PASS |
| Monthly report and quota | The breakdown matched the total. The script checked `not_configured` and then verified a limit of `10` at usage `8`, `10` and `13`. | PASS |

The table records the trial on the deployed image. The remaining acceptance cases are linked to the hosted automated tests in [traceability](../requirements/traceability.md). The full acceptance protocol and NFR measurements are due for the release candidate at CP4.
