from fastapi import APIRouter, Request

from meterly.errors import REQUEST_ID_HEADER, error_responses
from meterly.schemas import Health, Ready
from meterly.services.readiness import check_readiness

router = APIRouter(tags=["Operations"])


@router.get(
    "/health",
    operation_id="health",
    response_model=Health,
    responses={
        200: {"headers": REQUEST_ID_HEADER},
        **error_responses(500),
    },
)
def health() -> Health:
    return Health()


@router.get(
    "/ready",
    operation_id="ready",
    response_model=Ready,
    responses={
        200: {"headers": REQUEST_ID_HEADER},
        **error_responses(503, 500),
    },
)
def ready(request: Request) -> Ready:
    check_readiness(request.app.state.database.engine, request.app.state.settings.alembic_config)
    return Ready()
