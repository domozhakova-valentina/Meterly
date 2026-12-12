from typing import Annotated

from fastapi import APIRouter, Path

from meterly.api.dependencies import SessionDependency, WorkspaceDependency
from meterly.errors import REQUEST_ID_HEADER, error_responses
from meterly.schemas import Customer, Identifier, Meter
from meterly.services import registry

router = APIRouter(prefix="/v1", tags=["Registry"])


@router.post(
    "/customers",
    operation_id="createCustomer",
    status_code=201,
    responses={
        **error_responses(401, 409, 413, 415, 422, 503, 500),
        201: {"headers": REQUEST_ID_HEADER},
    },
)
def create_customer(
    body: Customer, session: SessionDependency, workspace: WorkspaceDependency
) -> Customer:
    return registry.create_customer(session, workspace.id, body)


@router.get(
    "/customers/{customer_id}",
    operation_id="getCustomer",
    responses={**error_responses(401, 404, 422, 503, 500), 200: {"headers": REQUEST_ID_HEADER}},
)
def get_customer(
    customer_id: Annotated[Identifier, Path()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
) -> Customer:
    return registry.get_customer(session, workspace.id, customer_id)


@router.post(
    "/meters",
    operation_id="createMeter",
    status_code=201,
    responses={
        **error_responses(401, 409, 413, 415, 422, 503, 500),
        201: {"headers": REQUEST_ID_HEADER},
    },
)
def create_meter(body: Meter, session: SessionDependency, workspace: WorkspaceDependency) -> Meter:
    return registry.create_meter(session, workspace.id, body)


@router.get(
    "/meters/{meter_code}",
    operation_id="getMeter",
    responses={**error_responses(401, 404, 422, 503, 500), 200: {"headers": REQUEST_ID_HEADER}},
)
def get_meter(
    meter_code: Annotated[Identifier, Path()],
    session: SessionDependency,
    workspace: WorkspaceDependency,
) -> Meter:
    return registry.get_meter(session, workspace.id, meter_code)
