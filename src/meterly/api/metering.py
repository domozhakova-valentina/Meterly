from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from meterly.api.dependencies import SessionDependency, WorkspaceDependency
from meterly.errors import REQUEST_ID_HEADER, error_responses
from meterly.schemas import EventAccepted, EventInput, EventReplay, EventResult, Usage, UsageQuery
from meterly.services import metering

ClockDependency = Annotated[datetime, Depends(metering.utc_now)]
router = APIRouter(prefix="/v1", tags=["Metering"])


@router.post(
    "/events",
    operation_id="recordEvent",
    status_code=201,
    response_model=EventResult,
    responses={
        **error_responses(401, 404, 409, 413, 415, 422, 503, 500),
        200: {"model": EventReplay, "headers": REQUEST_ID_HEADER},
        201: {"model": EventAccepted, "headers": REQUEST_ID_HEADER},
    },
)
def record_event(
    body: EventInput,
    response: Response,
    session: SessionDependency,
    workspace: WorkspaceDependency,
    now: ClockDependency,
) -> EventResult:
    result = metering.record_event(session, workspace.id, body, now)
    response.status_code = 201 if result.status == "accepted" else 200
    return result


@router.get(
    "/usage",
    operation_id="getUsage",
    response_model=Usage,
    responses={**error_responses(401, 404, 422, 503, 500), 200: {"headers": REQUEST_ID_HEADER}},
)
def get_usage(
    query: Annotated[UsageQuery, Query()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
    now: ClockDependency,
) -> Usage:
    return metering.get_usage(session, workspace.id, query, now)
