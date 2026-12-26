# Meterly user stories

Valentina Domozhakova · CP4 · All six stories are implemented and required for the [MVP](usm.md).

A workspace belongs to one SaaS team. Its API key identifies the team for every request. A customer is a user of that team's product. A meter names what the team counts, such as requests or jobs. The operator and the application use the same workspace permissions.

A story is complete when its acceptance criteria, including error and access cases, pass. The [test mapping](traceability.md) links each story to the code and API operations. The [acceptance protocol](../acceptance/psi.md) records the results.

## US-001 — Register customers and meters

As a SaaS operator, I want to register customers and meters so I can tell whose usage each event records.

I start with a workspace key. I create a customer and a meter, then read both records before sending the first event. Each ID belongs to my workspace and the meter keeps its original unit.

- **AC-001** Given a workspace A with no customer `c1` or meter `requests`, when I create customer `c1` and meter `requests` with unit `request`, then both requests return 201. Reading either record returns 200 and the values I sent.
- **AC-002** Given `requests` already exists in A, when I register it again, then I get 409 and the original meter stays in place.
- **AC-003** Given a customer exists only in A, when I look it up with B's key, then I get 404. If B registers the same ID, its key retrieves B's own record.

BR-001/003/004 · R-01/06 · NFR-003/004/006 · B-001/002 · AT-001/002

## US-002 — Record a usage event

As a developer, I want to send an event when a customer uses the service so that the monthly report includes that activity.

The customer and meter must exist in my workspace. I send an event ID, the two identifiers, a timestamp and a positive integer quantity. The API stores the event before acknowledging it.

- **AC-004** Given zero usage for `c1` and `requests` this month, when I send `e1` with quantity 3, then I get 201 and the monthly total is 3.
- **AC-005** Given a quantity of 0 or −1, when I submit the event, then I get 422 and the total stays the same.
- **AC-006** Given a customer or meter exists only in A, when I send an event for it with B's key, then I get 404 and neither workspace records the event.
- **AC-007** Given a new event ID, when its UTC timestamp falls outside the current month or more than 60 seconds ahead of server time, then I get 422 and usage stays the same. The 60-second allowance ends at the month boundary.

BR-001/004 · R-01/03/04/05 · NFR-001/002/003/005 · B-003/004 · AT-003/004

## US-003 — Retry an event safely

As a developer, I want to retry a request after a timeout so that a lost response cannot double a customer's usage.

I reuse the event ID and the original payload. Meterly compares the customer, meter, quantity and UTC timestamp within my workspace. I can retry an accepted event even after the month ends.

- **AC-008** Given the API accepted `e1` for 3 units, when I submit it five more times with the same data, then each retry returns 200 and the report shows one event for 3 units.
- **AC-009** Given an accepted event `e1` for 3 units, when I send `e1` with quantity 4, then I get 409 and the total stays at 3.
- **AC-010** Given a fresh ID, when two identical requests arrive together, then one returns 201 and the other returns 200. The total increases once.

BR-001 · R-01/02 · NFR-002/005 · B-005 · AT-005/006

## US-004 — Read monthly usage

As a SaaS operator, I want to see the events behind a monthly total so I can explain it to a customer.

I select a customer, meter and UTC month in my workspace. The report lists the accepted events in time order and gives their sum. I can also look up an earlier month.

- **AC-011** Given two events for 3 and 2 units and a retry of the first, when I read usage, then `used` is 5 and the report lists two events.
- **AC-012** Given events across several customers, meters and months, when I request one pair and month, then only matching events count. An empty month returns 0 and an empty list.
- **AC-013** Given a pair exists only in A, when I request its usage with B's key, then I get 404. For shared IDs, B sees only its own events and total.

BR-001/002/004 · R-01/02/03/04 · NFR-001/003/004/007 · B-006 · AT-007/008

## US-005 — Set a monthly limit

As a SaaS operator, I want to set a customer's allowance so the application can compare usage with the customer's plan.

I choose an existing customer and meter in my workspace and send a non-negative integer limit. A change takes effect immediately and replaces the previous limit.

- **AC-014** Given `c1` and `requests`, when I set the limit to 10, then the API returns 200 and the next read shows 10.
- **AC-015** Given a limit of 10, when I change it to 20, then the status shows 20 and the pair has one active quota.
- **AC-016** Given a limit of 10 for a customer in A, when I try −1 or 1.5, then I get 422. When I try to change the limit with B's key and the customer exists only in A, I get 404. The limit stays at 10.

BR-003 · R-01/07 · NFR-003/006 · B-007 · AT-009/010

## US-006 — Check quota status

As a developer, I want to see how much of a customer's allowance remains so the application can decide whether to accept another job.

Before starting a job, I ask for the current month's status for a customer and meter in my workspace. The response includes the month boundaries and usage so far. A zero limit is reached even with zero usage. The application handles enforcement.

- **AC-017** Given a limit of 10 and usage of 8, when I check status, then `remaining` is 2 and `reached` is false.
- **AC-018** Given a limit of 10 and usage of 10, when I check status, then `remaining` is 0 and `reached` is true.
- **AC-019** Given a limit of 10 and usage of 13, when I check status, then `used` is 13, `remaining` is 0 and `reached` is true.
- **AC-020** Given a pair with usage and no limit, when I check status, then I get `not_configured` and the actual usage. The `limit`, `remaining` and `reached` fields are null.

BR-003/004 · R-01/04/07/08 · NFR-001/003/005/007 · B-008 · AT-011/012
