from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from meterly.errors import ApiError, unavailable
from meterly.models import UsageEvent
from meterly.repositories import metering as repository
from meterly.schemas import Contribution, EventInput, EventResult, Usage, UsageQuery


def utc_now() -> datetime:
    return datetime.now(UTC)


def month_period(month: str, now: datetime) -> tuple[datetime, datetime]:
    year, number = map(int, month.split("-"))
    if not 1 <= year <= 9998 or (year, number) > (now.year, now.month):
        raise ApiError(422, "validation_error", "Month must be a current or historical UTC month.")
    start = datetime(year, number, 1, tzinfo=UTC)
    if number == 12:
        end = datetime(year + 1, 1, 1, tzinfo=UTC)
    else:
        end = datetime(year, number + 1, 1, tzinfo=UTC)
    return start, end


def validate_event_time(timestamp: datetime, now: datetime) -> None:
    same_month = (timestamp.year, timestamp.month) == (now.year, now.month)
    if not same_month or timestamp > now + timedelta(seconds=60):
        raise ApiError(
            422, "event_time_out_of_range", "New event is outside the permitted UTC time window."
        )


def replay_result(existing: UsageEvent, event: EventInput) -> EventResult:
    canonical = (event.customer_id, event.meter_code, event.quantity, event.timestamp)
    stored = (existing.customer_id, existing.meter_code, existing.quantity, existing.occurred_at)
    if canonical != stored:
        raise ApiError(
            409, "event_id_conflict", "Event ID already exists with different canonical payload."
        )
    return EventResult(
        event_id=existing.event_id, status="already_accepted", quantity=existing.quantity
    )


def require_entities(
    session: Session, workspace_id: UUID, customer_id: str, meter_code: str
) -> None:
    if not repository.entities_exist(session, workspace_id, customer_id, meter_code):
        raise ApiError(404, "not_found", "Customer or meter not found in this workspace.")


def record_event(
    session: Session, workspace_id: UUID, event: EventInput, now: datetime
) -> EventResult:
    existing = repository.find_event(session, workspace_id, event.event_id)
    if existing is not None:
        return replay_result(existing, event)
    validate_event_time(event.timestamp, now)
    require_entities(session, workspace_id, event.customer_id, event.meter_code)
    inserted = repository.insert_event(session, workspace_id, event)
    if inserted is None:
        # A separate READ COMMITTED statement sees the winning concurrent INSERT.
        winner = repository.find_event(session, workspace_id, event.event_id)
        if winner is None:
            raise unavailable()
        return replay_result(winner, event)
    try:
        session.commit()
    except SQLAlchemyError:
        # Commit outcome may be uncertain: the caller must retry the same ID.
        try:
            session.rollback()
        finally:
            # Even rollback can fail after a connection loss; the outcome remains uncertain.
            raise unavailable() from None
    return EventResult(event_id=event.event_id, status="accepted", quantity=event.quantity)


def get_usage(session: Session, workspace_id: UUID, query: UsageQuery, now: datetime) -> Usage:
    start, end = month_period(query.month, now)
    require_entities(session, workspace_id, query.customer_id, query.meter_code)
    rows = repository.list_events(
        session, workspace_id, query.customer_id, query.meter_code, start, end
    )
    # Sum and complete detail come from a single statement snapshot, using exact integers.
    return Usage(
        customer_id=query.customer_id,
        meter_code=query.meter_code,
        month=query.month,
        period_start=start,
        period_end=end,
        used=sum(row.quantity for row in rows),
        events=[
            Contribution(
                event_id=row.event_id,
                quantity=row.quantity,
                timestamp=row.occurred_at.astimezone(UTC),
            )
            for row in rows
        ],
    )
