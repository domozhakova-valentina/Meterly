# Meterly product brief

Owner: Valentina Domozhakova. Version: CP4. Original brief: `cp1`.

## 1. Product and users

Meterly is an API for B2B SaaS teams that need to count customer usage, check monthly limits and explain where the usage numbers come from.

| User | Need |
|---|---|
| SaaS developer | Send usage events and retry them safely after a network or service error. |
| SaaS operator or product owner | Set limits, inspect customer usage and understand the events behind the total. |
| Technical founder or engineering lead | Choose and integrate a metering solution. |

The target segment is small SaaS teams with measurable usage, such as API calls, document-processing jobs or compute units.

## 2. Problem

A product can count API calls or completed jobs in a database. When the number is also used for monthly allowances and reports, the team needs to handle repeat submissions, keep event history, isolate customers and define monthly boundaries.

For example, a document-processing service gives a customer 100 jobs each month. If the service resends an event after a lost HTTP response, the completed job should still count once. The operator needs to explain the total. The application needs to know how many jobs remain.

Meterly stores individual events and calculates usage for each customer, meter and UTC month. The application can query a quota before making its own decision.

## 3. Alternatives

| Alternative | Strength | Consideration |
|---|---|---|
| In-house PostgreSQL or Supabase counter | Simple and inexpensive for a small product | The development team implements and maintains retry, isolation and reporting rules. |
| Stripe Billing | Usage-based pricing and invoices | Suits users who also want billing and payment workflows. |
| Lago | Metering and monetization | Covers subscriptions, credits and invoices as part of a wider platform. |
| OpenMeter | Usage metering and allowances | A close alternative with a wider range of capabilities. |

Meterly's MVP focuses on integer events, deduplication, readable event totals and monthly quota status. It provides a small integration API.

Sources: [Stripe](https://docs.stripe.com/billing/subscriptions/usage-based), [Lago](https://getlago.com/platform/usage-metering), [OpenMeter](https://openmeter.io/docs/metering/overview).

## 4. Initial feedback

I asked developers how they handle usage tracking and billing in a [discussion on r/micro_saas](https://www.reddit.com/r/micro_saas/comments/1xf10w7/how_do_you_handle_usage_tracking_and_billing_in/).

One developer described counting usage in Supabase and blocking customers at their limit. Another uses a credit balance with Stripe for payment. A third highlighted the need to handle retries and explain usage in metering separately from billing. These comments suggest that reliable retry behavior and clear usage reports are worth testing. This was a small qualitative discussion, with no representative demand or revenue estimates.

## 5. MVP scope

The MVP covers two scenarios in the [story map](../requirements/usm.md).

- **Usage accounting:** register a customer and meter, submit an event, retry it and retrieve the monthly total with its accepted events.
- **Quota status:** configure a monthly limit, record usage and retrieve the remaining amount and whether the limit is reached.

Required features are workspace API keys, data isolation, a customer/meter registry, persistent event storage, request validation, idempotency, a monthly report and quota settings/status. Both scenarios can be demonstrated through the API.

Out of scope: billing, invoices, payments, subscriptions, pricing tiers, usage reservations, automatic enforcement, notifications, late-event corrections and custom billing calendars.

## 6. Business requirements

| ID | Goal and stakeholder | Target / measurement |
|---|---|---|
| BR-001 | Developers can trust the totals | All agreed acceptance cases match the expected totals, including retries and period boundaries. |
| BR-002 | Operators can explain each total | An independent reviewer can reconstruct a prepared demo total from its accepted events. |
| BR-003 | Applications can make quota decisions | All below-limit, at-limit, above-limit and missing-quota cases give the defined response. |
| BR-004 | Developers can integrate the API easily | Complete an event → usage → quota sample within 30 minutes after service startup. |

Results are linked in the [traceability matrix](../requirements/traceability.md).

## 7. Business rules

- **R-01 — Isolation.** Workspace credentials apply to the workspace's own customers, meters, events and quotas.
- **R-02 — Idempotency.** An event ID is unique within its workspace. The same ID and payload count once. A changed payload returns a conflict.
- **R-03 — Quantity.** Each accepted event has a positive integer quantity.
- **R-04 — Period.** The monthly total covers a UTC calendar month, from its first instant up to the first instant of the next month.
- **R-05 — Event time.** New events belong to the current UTC month and may be at most 60 seconds ahead of server time within the same month. An identical accepted event remains replayable after month end.
- **R-06 — Meter.** The unit is fixed when the meter is created.
- **R-07 — Quota.** One active limit per workspace, customer and meter. Remaining usage is `max(0, limit - used)` and the quota is reached when `used >= limit`. A missing limit returns `not_configured`.
- **R-08 — Billing boundary.** Meterly tracks usage and reports quota status. The host application decides how to enforce its allowance.

## 8. Risks

Probability and impact are qualitative assessments. Valentina owns all items.

| ID | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| RK-01 | A database counter is enough for the intended users | High | High | Test the value of reliable retries and explainable totals with developers. |
| RK-02 | Scope grows into billing and pricing | High | High | Keep the agreed MVP focused on metering and quotas. |
| RK-03 | Retried or concurrent requests increase usage twice | Medium | High | Enforce event uniqueness and test concurrent submissions. |
| RK-04 | Month boundaries produce incorrect totals | Medium | High | Define UTC periods and test boundaries. |
| RK-05 | Usage is disclosed across workspaces | Medium | High | Scope reads and writes to authenticated workspaces and run isolation tests. |

Detailed requirements: [USM](../requirements/usm.md), [user stories](../requirements/stories.md), [NFRs](../requirements/nfr.md), [backlog](../requirements/backlog.md) and [quality report](../quality/report.md).
