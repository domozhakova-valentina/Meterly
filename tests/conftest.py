from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeoutError

from meterly.api.dependencies import WorkspaceDependency
from meterly.config import Settings
from meterly.main import create_app
from meterly.schemas import EventInput


@pytest.fixture
def app() -> FastAPI:
    application = create_app(
        Settings(
            database_url=SecretStr("postgresql+psycopg://unused@127.0.0.1:1/unavailable"),
            _env_file=None,
        )
    )

    # Test-only routes exercise foundation components without advertising step-2 endpoints.
    @application.post("/_test/input", include_in_schema=False)
    def validate_input(body: EventInput) -> dict[str, int]:
        return {"quantity": body.quantity}

    @application.get("/_test/auth", include_in_schema=False)
    def protected(workspace: WorkspaceDependency) -> dict[str, UUID]:
        return {"workspace_id": workspace.id}

    @application.get("/_test/crash/{sensitive_id}", include_in_schema=False)
    def crash(sensitive_id: str) -> None:
        raise RuntimeError(f"sensitive payload: {sensitive_id}")

    @application.get("/_test/db-error", include_in_schema=False)
    def database_error() -> None:
        raise OperationalError("sensitive statement", {"key": "sensitive-secret"}, Exception())

    @application.get("/_test/pool-timeout", include_in_schema=False)
    def pool_timeout() -> None:
        raise DatabaseTimeoutError("sensitive connection details")

    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def event_body() -> dict[str, object]:
    return {
        "event_id": "e1",
        "customer_id": "c1",
        "meter_code": "requests",
        "quantity": 5,
        "timestamp": datetime.now(UTC).isoformat(),
    }
