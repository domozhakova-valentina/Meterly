from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from test_metering import event, usage

from meterly.api.dependencies import get_session
from meterly.db import Database
from meterly.models import UsageEvent
from meterly.seed import DEMO_WORKSPACES

pytestmark = pytest.mark.postgres


def validate_response(response: Response, path: str, method: str) -> None:
    contract = yaml.safe_load(Path("api/openapi.yaml").read_text(encoding="utf-8"))
    expected = contract["paths"][path][method]["responses"][str(response.status_code)]
    schema = {
        **expected["content"]["application/json"]["schema"],
        "components": contract["components"],
    }
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(response.json())
    UUID(response.headers["X-Request-ID"])
    if response.status_code >= 400:
        assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_contract_success_replay_and_all_documented_event_errors(api: TestClient) -> None:
    for path in ("/health", "/ready"):
        validate_response(api.get(path), path, "get")
    for body in (
        event(),
        event(),
        event(quantity=9),
        event("invalid", 0),
        {**event("unknown"), "customer_id": "absent"},
    ):
        validate_response(api.post("/v1/events", json=body), "/v1/events", "post")
    for response in (
        api.post("/v1/events", content="text", headers={"Content-Type": "text/plain"}),
        api.post("/v1/events", content="x" * 16385, headers={"Content-Type": "application/json"}),
        api.post("/v1/events", json=event(), headers={"X-API-Key": "invalid"}),
    ):
        validate_response(response, "/v1/events", "post")
    params = {"customer_id": "c1", "meter_code": "requests", "month": "2026-11"}
    validate_response(api.get("/v1/usage", params=params), "/v1/usage", "get")
    assert usage(api)["used"] == 5


def test_database_outage_never_acknowledges_or_leaks_details(api: TestClient) -> None:
    def unavailable_session() -> Session:
        raise OperationalError("private database details", None, Exception("private-secret"))

    application = cast(FastAPI, api.app)
    application.dependency_overrides[get_session] = unavailable_session
    try:
        for response, path, method in (
            (api.post("/v1/events", json=event()), "/v1/events", "post"),
            (
                api.get(
                    "/v1/usage",
                    params={"customer_id": "c1", "meter_code": "requests", "month": "2026-11"},
                ),
                "/v1/usage",
                "get",
            ),
        ):
            assert response.status_code == 503
            validate_response(response, path, method)
            assert "private" not in response.text
    finally:
        del application.dependency_overrides[get_session]
    assert usage(api)["used"] == 0


def test_usage_half_open_boundaries_filters_and_new_connections(
    api: TestClient,
    migrated_database: Database,
) -> None:
    workspace_id = DEMO_WORKSPACES["workspace_a"]
    with migrated_database.sessions.begin() as session:
        for event_id, timestamp in (
            ("start", datetime(2026, 11, 1, tzinfo=UTC)),
            ("previous", datetime(2026, 10, 31, 23, 59, 59, tzinfo=UTC)),
            ("end", datetime(2026, 12, 1, tzinfo=UTC)),
        ):
            session.execute(
                insert(UsageEvent).values(
                    workspace_id=workspace_id,
                    event_id=event_id,
                    customer_id="c1",
                    meter_code="requests",
                    quantity=1_000_000_000,
                    occurred_at=timestamp,
                )
            )
    assert api.post("/v1/events", json=event()).status_code == 201
    assert (
        api.post("/v1/events", json={**event("other"), "meter_code": "a_jobs"}).status_code == 201
    )
    before = usage(api)
    assert before["used"] == 1_000_000_005
    # Read committed storage again through fresh connections.
    application = cast(FastAPI, api.app)
    application.state.database.engine.dispose()
    assert usage(api) == before
    assert usage(api, month="2026-10")["used"] == 1_000_000_000
