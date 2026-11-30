from fastapi import APIRouter, Request

from meterly.errors import ErrorResponse
from meterly.schemas import Health, Ready
from meterly.services.readiness import check_readiness

router = APIRouter(tags=["Operations"])
request_id_header = {
    "X-Request-ID": {
        "description": "Server-generated request correlation ID.",
        "schema": {"type": "string", "format": "uuid"},
    }
}


@router.get(
    "/health",
    operation_id="health",
    response_model=Health,
    responses={
        200: {"headers": request_id_header},
        500: {"model": ErrorResponse, "headers": request_id_header},
    },
)
def health() -> Health:
    return Health()


@router.get(
    "/ready",
    operation_id="ready",
    response_model=Ready,
    responses={
        200: {"headers": request_id_header},
        503: {"model": ErrorResponse, "headers": request_id_header},
        500: {"model": ErrorResponse, "headers": request_id_header},
    },
)
def ready(request: Request) -> Ready:
    check_readiness(request.app.state.database.engine, request.app.state.settings.alembic_config)
    return Ready()
