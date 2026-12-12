from typing import Annotated

from fastapi import APIRouter, Path

from meterly.api.dependencies import ClockDependency, SessionDependency, WorkspaceDependency
from meterly.errors import REQUEST_ID_HEADER, error_responses
from meterly.schemas import Identifier, Quota, QuotaInput, QuotaStatus
from meterly.services import quotas

router = APIRouter(prefix="/v1/quotas", tags=["Quotas"])


@router.put(
    "/{customer_id}/{meter_code}",
    operation_id="setQuota",
    responses={
        **error_responses(401, 404, 413, 415, 422, 503, 500),
        200: {"headers": REQUEST_ID_HEADER},
    },
)
def set_quota(
    customer_id: Annotated[Identifier, Path()],
    meter_code: Annotated[Identifier, Path()],
    body: QuotaInput,
    session: SessionDependency,
    workspace: WorkspaceDependency,
) -> Quota:
    return quotas.set_quota(session, workspace.id, customer_id, meter_code, body.limit)


@router.get(
    "/{customer_id}/{meter_code}",
    operation_id="getQuota",
    responses={**error_responses(401, 404, 422, 503, 500), 200: {"headers": REQUEST_ID_HEADER}},
)
def get_quota(
    customer_id: Annotated[Identifier, Path()],
    meter_code: Annotated[Identifier, Path()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
) -> Quota:
    return quotas.get_quota(session, workspace.id, customer_id, meter_code)


@router.get(
    "/{customer_id}/{meter_code}/status",
    operation_id="getQuotaStatus",
    responses={**error_responses(401, 404, 422, 503, 500), 200: {"headers": REQUEST_ID_HEADER}},
)
def get_quota_status(
    customer_id: Annotated[Identifier, Path()],
    meter_code: Annotated[Identifier, Path()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
    now: ClockDependency,
) -> QuotaStatus:
    return quotas.get_quota_status(session, workspace.id, customer_id, meter_code, now)
