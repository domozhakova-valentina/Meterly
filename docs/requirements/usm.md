# Meterly user story map

Valentina Domozhakova · CP4 · [Visual map](usm.svg)

| Release slice | 1. Configure — operator | 2. Record — SaaS application | 3. Inspect — operator / application | 4. Decide — SaaS application |
|---|---|---|---|---|
| **MVP (Must-have)** | **US-001** Register customer and meter<br>**US-005** Set monthly quota | **US-002** Submit event<br>**US-003** Retry without double-counting | **US-004** Read the monthly total and the events behind it | **US-006** Check the remaining allowance and decide whether to proceed |
| **Next release** | Bulk import and quota change history | Batch ingestion and late-event corrections | Usage trends and downloadable reports | Threshold alerts and webhooks |
| **Outside Meterly's scope** | Subscriptions and pricing plans | Payment transactions | Invoice generation and financial reconciliation | Automatically blocking requests in the host application |

## Two end-to-end scenarios

**Usage.** The operator registers a customer and meter (US-001). The application sends an event (US-002) and repeats it after a timeout (US-003). The operator checks the monthly report and finds one entry for the event (US-004).

**Quota.** The operator sets a limit (US-005). The application records usage (US-002) and checks how much remains (US-006). It then decides whether to accept another job.

The table is the editable source for the diagram. See the [user stories](stories.md) and [backlog](backlog.md).
