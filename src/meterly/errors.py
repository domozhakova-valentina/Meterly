from typing import Any
from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    error: str
    message: str
    request_id: UUID


class ApiError(Exception):
    def __init__(self, status: int, error: str, message: str) -> None:
        super().__init__(error)
        self.status = status
        self.error = error
        self.message = message


REQUEST_ID_HEADER = {
    "X-Request-ID": {
        "description": "Server-generated request correlation ID.",
        "schema": {"type": "string", "format": "uuid"},
    }
}


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Describe the shared error envelope in the generated OpenAPI."""
    return {status: {"model": ErrorResponse, "headers": REQUEST_ID_HEADER} for status in statuses}


def error_response(request: Request, error: ApiError) -> JSONResponse:
    headers = {"WWW-Authenticate": 'APIKey realm="Meterly"'} if error.status == 401 else None
    return JSONResponse(
        status_code=error.status,
        content={
            "error": error.error,
            "message": error.message,
            "request_id": request.state.request_id,
        },
        headers=headers,
    )


def unavailable() -> ApiError:
    return ApiError(503, "service_unavailable", "Service is temporarily unavailable.")
