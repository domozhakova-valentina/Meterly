import os
import secrets
from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeoutError

from meterly.api.dependencies import WorkspaceDependency
from meterly.config import Settings
from meterly.db import Database
from meterly.main import create_app
from meterly.schemas import EventInput
from meterly.seed import DEMO_WORKSPACES, provision_demo
from meterly.services.metering import utc_now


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


@pytest.fixture
def pg_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    raw_url = os.environ.get("METERLY_TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip("Set METERLY_TEST_DATABASE_URL to run real PostgreSQL foundation checks")
    schema = f"meterly_test_{uuid4().hex}"
    base_url = make_url(raw_url)
    engine = create_engine(base_url, hide_parameters=True)
    with engine.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    url = base_url.update_query_dict({"options": f"-csearch_path={schema}"})
    connection_url = url.render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", connection_url)
    try:
        yield Settings(database_url=SecretStr(connection_url), _env_file=None)
    finally:
        # Only the unique schema created by this fixture is removed, never public/user tables.
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        engine.dispose()


@pytest.fixture
def migrated_database(pg_environment: Settings) -> Iterator[Database]:
    command.upgrade(Config(str(pg_environment.alembic_config)), "head")
    database = Database(pg_environment)
    try:
        yield database
    finally:
        database.close()


@pytest.fixture
def demo_keys() -> dict[str, str]:
    return {label: secrets.token_urlsafe(32) for label in DEMO_WORKSPACES}


@pytest.fixture
def api(
    migrated_database: Database, pg_environment: Settings, demo_keys: dict[str, str]
) -> Iterator[TestClient]:
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
    app = create_app(pg_environment)
    app.dependency_overrides[utc_now] = lambda: datetime(2026, 11, 30, 23, 59, 30, tzinfo=UTC)
    with TestClient(app) as client:
        client.headers["X-API-Key"] = demo_keys["workspace_a"]
        yield client
