from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from meterly.models import UsageEvent
from meterly.repositories.registry import find_customer, find_meter
from meterly.schemas import EventInput


def entities_exist(session: Session, workspace_id: UUID, customer_id: str, meter_code: str) -> bool:
    return (
        find_customer(session, workspace_id, customer_id) is not None
        and find_meter(session, workspace_id, meter_code) is not None
    )


def find_event(session: Session, workspace_id: UUID, event_id: str) -> UsageEvent | None:
    return session.scalar(
        select(UsageEvent).where(
            UsageEvent.workspace_id == workspace_id,
            UsageEvent.event_id == event_id,
        )
    )


def insert_event(session: Session, workspace_id: UUID, event: EventInput) -> UsageEvent | None:
    return session.scalar(
        insert(UsageEvent)
        .values(
            workspace_id=workspace_id,
            event_id=event.event_id,
            customer_id=event.customer_id,
            meter_code=event.meter_code,
            quantity=event.quantity,
            occurred_at=event.timestamp,
        )
        .on_conflict_do_nothing(index_elements=["workspace_id", "event_id"])
        .returning(UsageEvent)
    )


def event_period_filter(
    workspace_id: UUID,
    customer_id: str,
    meter_code: str,
    start: datetime,
    end: datetime,
) -> ColumnElement[bool]:
    return and_(
        UsageEvent.workspace_id == workspace_id,
        UsageEvent.customer_id == customer_id,
        UsageEvent.meter_code == meter_code,
        UsageEvent.occurred_at >= start,
        UsageEvent.occurred_at < end,
    )


def list_events(
    session: Session,
    workspace_id: UUID,
    customer_id: str,
    meter_code: str,
    start: datetime,
    end: datetime,
) -> list[UsageEvent]:
    return list(
        session.scalars(
            select(UsageEvent)
            .where(event_period_filter(workspace_id, customer_id, meter_code, start, end))
            .order_by(UsageEvent.occurred_at, UsageEvent.event_id)
        )
    )
