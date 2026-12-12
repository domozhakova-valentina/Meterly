import io
import json
import logging
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from helpers import event, usage, validate_response
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from meterly.api.dependencies import get_session
from meterly.db import Database
from meterly.middleware import logger
from meterly.models import UsageEvent
from meterly.repositories import metering as repository
from meterly.seed import DEMO_WORKSPACES

pytestmark = pytest.mark.postgres


def test_event_and_usage_responses_match_contract(api: TestClient) -> None:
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
    for changes in ({"customer_id": "absent"}, {"month": "invalid"}):
        validate_response(api.get("/v1/usage", params={**params, **changes}), "/v1/usage", "get")
    assert usage(api)["used"] == 5


def test_registered_entities_can_be_retrieved_and_used_for_metering(api: TestClient) -> None:
    customer = {"customer_id": "new-client"}
    meter = {"meter_code": "new-tasks", "unit": "task"}
    for path, identifier_field, body in (
        ("/v1/customers", "customer_id", customer),
        ("/v1/meters", "meter_code", meter),
    ):
        created = api.post(path, json=body)
        assert created.status_code == 201
        assert created.json() == body
        validate_response(created, path, "post")

        record = api.get(f"{path}/{body[identifier_field]}")
        assert record.status_code == 200
        assert record.json() == body
        validate_response(record, f"{path}/{{{identifier_field}}}", "get")

    target = {"customer_id": customer["customer_id"], "meter_code": meter["meter_code"]}
    assert api.post("/v1/events", json={**event(), **target}).status_code == 201
    assert usage(api, **target)["used"] == 5


@pytest.mark.parametrize(
    ("path", "identifier_field", "body", "repeated_body", "error_code"),
    [
        ("/v1/customers", "customer_id", {"customer_id": "new-client"}, {}, "duplicate_customer"),
        (
            "/v1/meters",
            "meter_code",
            {"meter_code": "new-tasks", "unit": "task"},
            {"unit": "job"},
            "duplicate_meter",
        ),
    ],
)
def test_registry_conflicts_and_missing_records_are_workspace_scoped(
    api: TestClient,
    demo_keys: dict[str, str],
    path: str,
    identifier_field: str,
    body: dict[str, str],
    repeated_body: dict[str, str],
    error_code: str,
) -> None:
    assert api.post(path, json=body).status_code == 201
    modified = {**body, **repeated_body}
    duplicate = api.post(path, json=modified)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"] == error_code
    validate_response(duplicate, path, "post")

    record_path = f"{path}/{body[identifier_field]}"
    other_workspace = {"X-API-Key": demo_keys["workspace_b"]}
    foreign = api.get(record_path, headers=other_workspace)
    missing = api.get(f"{path}/unknown-id", headers=other_workspace)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json()["error"] == missing.json()["error"] == "not_found"
    assert foreign.json()["message"] == missing.json()["message"]
    validate_response(foreign, f"{path}/{{{identifier_field}}}", "get")

    assert api.post(path, json=modified, headers=other_workspace).status_code == 201
    assert api.get(record_path, headers=other_workspace).json() == modified
    assert api.get(record_path).json() == body


def test_registry_validates_input_and_requires_workspace_credentials(api: TestClient) -> None:
    for response, path, method, status in (
        (api.post("/v1/customers", json={"customer_id": "_invalid"}), "/v1/customers", "post", 422),
        (
            api.post("/v1/customers", json={"customer_id": "ok", "workspace_id": "other"}),
            "/v1/customers",
            "post",
            422,
        ),
        (
            api.post("/v1/meters", json={"meter_code": "valid", "unit": "with spaces"}),
            "/v1/meters",
            "post",
            422,
        ),
        (api.get("/v1/meters/_invalid"), "/v1/meters/{meter_code}", "get", 422),
        (api.get("/v1/customers/_invalid"), "/v1/customers/{customer_id}", "get", 422),
        (
            api.get("/v1/customers/c1", headers={"X-API-Key": "invalid"}),
            "/v1/customers/{customer_id}",
            "get",
            401,
        ),
    ):
        assert response.status_code == status
        validate_response(response, path, method)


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


def test_unexpected_failure_is_a_sanitized_contract_error(
    api: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_insert(session: Session, workspace_id: UUID, body: object) -> None:
        raise RuntimeError("private customer payload")

    monkeypatch.setattr(repository, "insert_event", fail_insert)
    response = api.post("/v1/events", json=event())
    assert response.status_code == 500
    validate_response(response, "/v1/events", "post")
    assert "private" not in response.text
    assert usage(api)["used"] == 0


def test_100_request_logs_have_ids_outcomes_and_no_sensitive_data(
    api: TestClient,
    demo_keys: dict[str, str],
) -> None:
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    logger.addHandler(handler)
    request_ids = set()
    try:
        for number in range(50):
            body = event(f"sensitive-event-{number}")
            for expected_status in (201, 200):
                response = api.post("/v1/events", json=body)
                assert response.status_code == expected_status
                request_ids.add(response.headers["X-Request-ID"])
    finally:
        logger.removeHandler(handler)
    records = [json.loads(line) for line in output.getvalue().splitlines()]
    assert len(records) == len(request_ids) == 100
    assert {record["request_id"] for record in records} == request_ids
    assert all(
        record["duration_ms"] >= 0 and record["operation"] == "/v1/events" for record in records
    )
    assert [record["status"] for record in records].count(201) == 50
    assert [record["status"] for record in records].count(200) == 50
    assert "sensitive-event" not in output.getvalue()
    assert all(key not in output.getvalue() for key in demo_keys.values())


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
    assert (
        api.post(
            "/v1/events", json={**event("other-customer"), "customer_id": "a_only"}
        ).status_code
        == 201
    )
    before = usage(api)
    assert before["used"] == 1_000_000_005
    # Read committed storage again through fresh connections.
    application = cast(FastAPI, api.app)
    application.state.database.engine.dispose()
    assert usage(api) == before
    assert usage(api, month="2026-10")["used"] == 1_000_000_000
