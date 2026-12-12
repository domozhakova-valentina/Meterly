from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from meterly.models import Quota, UsageEvent
from meterly.repositories.metering import event_period_filter


def find_quota(
    session: Session, workspace_id: UUID, customer_id: str, meter_code: str
) -> Quota | None:
    return session.get(Quota, (workspace_id, customer_id, meter_code))


def upsert_quota(
    session: Session, workspace_id: UUID, customer_id: str, meter_code: str, limit: int
) -> None:
    statement = insert(Quota).values(
        workspace_id=workspace_id, customer_id=customer_id, meter_code=meter_code, limit_value=limit
    )
    session.execute(
        statement.on_conflict_do_update(
            index_elements=[Quota.workspace_id, Quota.customer_id, Quota.meter_code],
            set_={"limit_value": statement.excluded.limit_value, "updated_at": func.now()},
        )
    )


def read_quota_snapshot(
    session: Session,
    workspace_id: UUID,
    customer_id: str,
    meter_code: str,
    start: datetime,
    end: datetime,
) -> tuple[int | None, int]:
    quota_limit = (
        select(Quota.limit_value)
        .where(
            Quota.workspace_id == workspace_id,
            Quota.customer_id == customer_id,
            Quota.meter_code == meter_code,
        )
        .scalar_subquery()
    )
    limit, used = session.execute(
        select(quota_limit, func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
            event_period_filter(workspace_id, customer_id, meter_code, start, end)
        )
    ).one()
    # PostgreSQL sums BIGINT as NUMERIC to preserve exact totals past the BIGINT range.
    return limit, int(used)
