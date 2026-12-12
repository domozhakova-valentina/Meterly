from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DisconnectionError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeoutError
from starlette.exceptions import HTTPException

from meterly.api.metering import router as metering_router
from meterly.api.operations import router
from meterly.api.quotas import router as quotas_router
from meterly.api.registry import router as registry_router
from meterly.config import Settings
from meterly.db import Database
from meterly.errors import ApiError, error_response, unavailable
from meterly.middleware import RequestMiddleware, configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings)
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            database.close()

    app = FastAPI(title="Meterly API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.add_middleware(RequestMiddleware)

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(
            request, ApiError(422, "validation_error", "Invalid path, query or body.")
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    @app.exception_handler(DisconnectionError)
    @app.exception_handler(DatabaseTimeoutError)
    async def handle_database_error(request: Request, exc: Exception) -> JSONResponse:
        return error_response(request, unavailable())

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return error_response(request, ApiError(404, "not_found", "Resource not found."))
        if exc.status_code == 400:
            return error_response(
                request, ApiError(422, "validation_error", "Invalid request body.")
            )
        return error_response(
            request, ApiError(exc.status_code, "validation_error", "Invalid request.")
        )

    app.include_router(router)
    app.include_router(metering_router)
    app.include_router(registry_router)
    app.include_router(quotas_router)
    return app
