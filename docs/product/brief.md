# Meterly product brief

Valentina Domozhakova · CP4 · [Original brief](https://github.com/domozhakova-valentina/Meterly/blob/cp1/docs/product/brief.md)

## 1. Who needs Meterly

I chose small B2B SaaS teams that charge for a measurable activity, such as API calls or completed jobs. A developer needs a way to record usage. An operator needs to explain a customer's total. A founder or engineering lead decides whether to build a counter or use a service like Meterly.

## 2. The problem

A simple counter works until a request times out. Suppose the database saved a completed job but the application never received the response. If the application increments the counter again, the customer loses one job from their monthly allowance. The counter alone also makes it hard to find the duplicate.

Meterly stores the individual events. The application can retry a request with the same event ID and the operator can check the total against the event list.

## 3. Alternatives

| Option | What the team gets | What the team needs to consider |
|---|---|---|
| PostgreSQL or Supabase counter | A small, inexpensive way to track usage | The team writes the retry, access and reporting logic. |
| [Stripe Billing](https://docs.stripe.com/billing/subscriptions/usage-based) | Usage-based pricing and invoices | It fits teams that also need payment processing. |
| [Lago](https://getlago.com/platform/usage-metering) | Metering, credits and subscriptions | It covers a wider billing workflow. |
| [OpenMeter](https://openmeter.io/docs/metering/overview) | Usage metering and allowances | It covers more metering cases than this project. |

## 4. Initial feedback

I asked developers how they track usage and handle billing in a [discussion on r/micro_saas](https://www.reddit.com/r/micro_saas/comments/1xf10w7/how_do_you_handle_usage_tracking_and_billing_in/).

One developer counts usage in Supabase and blocks requests at the limit. Another uses a credit balance and Stripe for payments. A third pointed out that retries and clear usage reports matter even when a separate service handles billing. I used these replies to choose the first two scenarios. The sample was too small to estimate demand.

## 5. MVP scope

The [story map](../requirements/usm.md) covers two tasks. A team can check a monthly total against the events behind it and see how much of a customer's allowance remains. Each team uses its own API key. Billing, payments, subscriptions and automatic enforcement stay with the host application.

## 6. Business requirements

| ID | Goal and stakeholder | Target / measurement |
|---|---|---|
| BR-001 | Developers can trust the totals | All agreed acceptance cases match the expected totals, including retries and period boundaries. |
| BR-002 | Operators can explain each total | An independent reviewer can reconstruct a prepared demo total from its accepted events. |
| BR-003 | Applications can make quota decisions | All below-limit, at-limit, above-limit and missing-quota cases give the defined response. |
| BR-004 | Developers can finish a sample integration | Record an event, check the total and read quota status within 30 minutes of startup. |

The [test mapping](../requirements/traceability.md#business-requirements) links each goal to its results.

## 7. Business rules

- **R-01 — Isolation.** Workspace credentials apply to the workspace's own customers, meters, events and quotas.
- **R-02 — Idempotency.** An event ID is unique within its workspace. The same ID and payload count once. A changed payload returns a conflict.
- **R-03 — Quantity.** Each accepted event has a positive integer quantity.
- **R-04 — Period.** The monthly total includes the start of the UTC month and excludes the start of the next one.
- **R-05 — Event time.** New events belong to the current UTC month and may be at most 60 seconds ahead of server time within the same month. An identical accepted event remains replayable after month end.
- **R-06 — Meter.** The unit is fixed when the meter is created.
- **R-07 — Quota.** Each customer and meter pair has at most one limit per workspace. The remaining allowance is `max(0, limit - used)` and the quota is reached when `used >= limit`. A missing limit returns `not_configured`.
- **R-08 — Billing boundary.** Meterly tracks usage and reports quota status. The host application decides how to enforce its allowance.

## 8. Risks

These ratings are my estimates.

| ID | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| RK-01 | A database counter is enough for the intended users | High | High | Ask developers when a counter falls short. |
| RK-02 | Scope grows into billing and pricing | High | High | Limit the MVP to usage and quotas. |
| RK-03 | Retried or concurrent requests increase usage twice | Medium | High | Use a unique event ID per workspace and test concurrent submissions. |
| RK-04 | Month boundaries produce incorrect totals | Medium | High | Define UTC periods and test boundaries. |
| RK-05 | Usage is disclosed across workspaces | Medium | High | Check the workspace key on every read and write. Test both workspaces with the same IDs. |
