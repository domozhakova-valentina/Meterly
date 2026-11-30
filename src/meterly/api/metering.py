from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response

from meterly.api.dependencies import SessionDependency, WorkspaceDependency
from meterly.api.operations import request_id_header
from meterly.errors import ErrorResponse
from meterly.schemas import EventAccepted, EventInput, EventReplay, EventResult, Usage, UsageQuery
from meterly.services import metering

ClockDependency = Annotated[datetime, Depends(metering.utc_now)]
router = APIRouter(prefix="/v1", tags=["Metering"])
errors: dict[int | str, dict[str, Any]] = {
    status: {"model": ErrorResponse, "headers": request_id_header}
    for status in (401, 404, 422, 503, 500)
}


@router.post(
    "/events",
    operation_id="recordEvent",
    status_code=201,
    response_model=EventResult,
    responses={
        **errors,
        200: {"model": EventReplay, "headers": request_id_header},
        201: {"model": EventAccepted, "headers": request_id_header},
        **{
            code: {"model": ErrorResponse, "headers": request_id_header} for code in (409, 413, 415)
        },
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
    responses={**errors, 200: {"headers": request_id_header}},
)
def get_usage(
    query: Annotated[UsageQuery, Query()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
    now: ClockDependency,
) -> Usage:
    return metering.get_usage(session, workspace.id, query, now)
