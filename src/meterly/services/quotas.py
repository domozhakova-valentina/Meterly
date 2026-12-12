from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from meterly.errors import ApiError
from meterly.repositories import quotas as repository
from meterly.schemas import Quota, QuotaConfigured, QuotaNotConfigured, QuotaStatus
from meterly.services.metering import month_period, require_entities


def set_quota(
    session: Session, workspace_id: UUID, customer_id: str, meter_code: str, limit: int
) -> Quota:
    require_entities(session, workspace_id, customer_id, meter_code)
    repository.upsert_quota(session, workspace_id, customer_id, meter_code, limit)
    session.commit()
    return Quota(customer_id=customer_id, meter_code=meter_code, limit=limit)


def get_quota(session: Session, workspace_id: UUID, customer_id: str, meter_code: str) -> Quota:
    quota = repository.find_quota(session, workspace_id, customer_id, meter_code)
    if quota is None:
        raise ApiError(404, "not_found", "Entity or quota not found.")
    return Quota(customer_id=customer_id, meter_code=meter_code, limit=quota.limit_value)


def get_quota_status(
    session: Session, workspace_id: UUID, customer_id: str, meter_code: str, now: datetime
) -> QuotaStatus:
    start, end = month_period(f"{now.year:04d}-{now.month:02d}", now)
    require_entities(session, workspace_id, customer_id, meter_code)
    limit, used = repository.read_quota_snapshot(
        session, workspace_id, customer_id, meter_code, start, end
    )
    if limit is None:
        return QuotaNotConfigured(
            customer_id=customer_id,
            meter_code=meter_code,
            period_start=start,
            period_end=end,
            status="not_configured",
            used=used,
            limit=None,
            remaining=None,
            reached=None,
        )
    return QuotaConfigured(
        customer_id=customer_id,
        meter_code=meter_code,
        period_start=start,
        period_end=end,
        status="configured",
        used=used,
        limit=limit,
        remaining=max(0, limit - used),
        reached=used >= limit,
    )
