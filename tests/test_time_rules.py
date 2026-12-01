from datetime import UTC, datetime

import pytest

from meterly.errors import ApiError
from meterly.models import UsageEvent
from meterly.schemas import EventInput
from meterly.services.metering import month_period, replay_result


@pytest.mark.parametrize(
    ("month", "end"),
    [
        ("2024-02", datetime(2024, 3, 1, tzinfo=UTC)),
        ("2025-12", datetime(2026, 1, 1, tzinfo=UTC)),
        ("0001-01", datetime(1, 2, 1, tzinfo=UTC)),
    ],
)
def test_calendar_periods(month: str, end: datetime) -> None:
    start, actual_end = month_period(month, datetime(2026, 12, 1, tzinfo=UTC))
    assert actual_end == end and start.day == 1 and start.tzinfo == UTC


@pytest.mark.parametrize("field", ["customer_id", "meter_code", "quantity", "timestamp"])
def test_every_canonical_field_is_part_of_replay_identity(field: str) -> None:
    body: dict[str, object] = {
        "event_id": "e",
        "customer_id": "c1",
        "meter_code": "requests",
        "quantity": 5,
        "timestamp": "2026-11-30T00:00:00Z",
    }
    original = EventInput.model_validate(body)
    stored = UsageEvent(
        event_id="e",
        customer_id="c1",
        meter_code="requests",
        quantity=5,
        occurred_at=original.timestamp,
    )
    assert replay_result(stored, original).status == "already_accepted"
    changes: dict[str, object] = {
        "customer_id": "c2",
        "meter_code": "jobs",
        "quantity": 6,
        "timestamp": "2026-11-30T00:00:01Z",
    }
    with pytest.raises(ApiError) as conflict:
        replay_result(stored, EventInput.model_validate({**body, field: changes[field]}))
    assert conflict.value.status == 409
