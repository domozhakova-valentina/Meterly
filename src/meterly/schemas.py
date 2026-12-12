import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema

Identifier = Annotated[
    str,
    Field(strict=True, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"),
]
TIMESTAMP_PATTERN = (
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-5][0-9]"
    r"(\.[0-9]{1,6})?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])"
)


def parse_timestamp(value: object) -> datetime:
    if not isinstance(value, str) or re.fullmatch(TIMESTAMP_PATTERN, value) is None:
        raise ValueError("Expected an RFC 3339 timestamp with at most six fractional digits")
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError("Invalid timestamp") from None


Timestamp = Annotated[
    datetime,
    BeforeValidator(parse_timestamp),
    WithJsonSchema({"type": "string", "format": "date-time", "pattern": f"^{TIMESTAMP_PATTERN}$"}),
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Customer(StrictModel):
    customer_id: Identifier


class Meter(StrictModel):
    meter_code: Identifier
    unit: Annotated[
        str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    ]


class EventInput(StrictModel):
    event_id: Identifier
    customer_id: Identifier
    meter_code: Identifier
    quantity: Annotated[int, Field(ge=1, le=1_000_000_000)]
    timestamp: Timestamp


class Health(StrictModel):
    status: Literal["ok"] = "ok"


class Ready(StrictModel):
    status: Literal["ready"] = "ready"


class EventResult(StrictModel):
    event_id: Identifier
    status: Literal["accepted", "already_accepted"]
    quantity: Annotated[int, Field(ge=1, le=1_000_000_000)]


class EventAccepted(EventResult):
    status: Literal["accepted"]


class EventReplay(EventResult):
    status: Literal["already_accepted"]


class UsageQuery(StrictModel):
    customer_id: Identifier
    meter_code: Identifier
    month: Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


class Contribution(StrictModel):
    event_id: Identifier
    quantity: Annotated[int, Field(ge=1, le=1_000_000_000)]
    timestamp: datetime


class Usage(StrictModel):
    customer_id: Identifier
    meter_code: Identifier
    month: str
    period_start: datetime
    period_end: datetime
    used: Annotated[int, Field(ge=0)]
    events: list[Contribution]


LimitValue = Annotated[int, Field(ge=0, le=9_007_199_254_740_991)]


class QuotaInput(StrictModel):
    limit: LimitValue


class Quota(QuotaInput):
    customer_id: Identifier
    meter_code: Identifier


class QuotaStatusBase(StrictModel):
    customer_id: Identifier
    meter_code: Identifier
    period_start: datetime
    period_end: datetime
    used: Annotated[int, Field(ge=0)]


class QuotaConfigured(QuotaStatusBase):
    status: Literal["configured"]
    limit: LimitValue
    remaining: LimitValue
    reached: bool


class QuotaNotConfigured(QuotaStatusBase):
    status: Literal["not_configured"]
    limit: None
    remaining: None
    reached: None


QuotaStatus = Annotated[QuotaConfigured | QuotaNotConfigured, Field(discriminator="status")]
