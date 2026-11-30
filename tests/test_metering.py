from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from meterly.config import Settings
from meterly.db import Database
from meterly.main import create_app
from meterly.models import UsageEvent
from meterly.repositories import metering as repository
from meterly.seed import provision_demo
from meterly.services.metering import utc_now

pytestmark = pytest.mark.postgres
NOW = datetime(2026, 11, 30, 23, 59, 30, tzinfo=UTC)


@pytest.fixture
def api(
    migrated_database: Database, pg_environment: Settings, demo_keys: dict[str, str]
) -> Iterator[TestClient]:
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
    app = create_app(pg_environment)
    app.dependency_overrides[utc_now] = lambda: NOW
    with TestClient(app) as client:
        client.headers["X-API-Key"] = demo_keys["workspace_a"]
        yield client


def event(event_id: str = "e1", quantity: int = 5) -> dict[str, object]:
    return {
        "event_id": event_id,
        "quantity": quantity,
        "customer_id": "c1",
        "meter_code": "requests",
        "timestamp": NOW.isoformat(),
    }


def usage(api: TestClient, **changes: str) -> dict[str, object]:
    response = api.get(
        "/v1/usage",
        params={"customer_id": "c1", "meter_code": "requests", "month": "2026-11", **changes},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


def test_event_retry_conflict_and_consistent_breakdown(api: TestClient) -> None:
    assert usage(api)["used"] == 0
    assert api.post("/v1/events", json=event()).status_code == 201
    equivalent = {**event(), "timestamp": "2026-12-01T07:59:30+08:00"}
    assert api.post("/v1/events", json=equivalent).status_code == 200
    assert api.post("/v1/events", json=event(quantity=9)).status_code == 409
    assert api.post("/v1/events", json=event("e0", 2)).status_code == 201
    result = usage(api)
    assert result["used"] == 7
    assert result["events"] == [
        {"event_id": "e0", "quantity": 2, "timestamp": "2026-11-30T23:59:30Z"},
        {"event_id": "e1", "quantity": 5, "timestamp": "2026-11-30T23:59:30Z"},
    ]
    assert result["period_start"] == "2026-11-01T00:00:00Z"
    assert result["period_end"] == "2026-12-01T00:00:00Z"
    assert usage(api, month="2026-10")["used"] == 0


def test_month_boundary_replay_and_new_historical_event(api: TestClient) -> None:
    assert api.post("/v1/events", json=event()).status_code == 201
    cast(FastAPI, api.app).dependency_overrides[utc_now] = lambda: datetime(2026, 12, 1, tzinfo=UTC)
    assert api.post("/v1/events", json=event()).status_code == 200
    rejected = api.post("/v1/events", json=event("new-old"))
    assert rejected.status_code == 422
    assert rejected.json()["error"] == "event_time_out_of_range"
    assert usage(api)["used"] == 5
    assert usage(api, month="2026-12")["used"] == 0


@pytest.mark.parametrize("timestamp", ["2026-10-31T23:59:59Z", "2026-12-01T00:00:00Z"])
def test_new_event_cannot_cross_month_even_with_skew(api: TestClient, timestamp: str) -> None:
    assert api.post("/v1/events", json={**event(), "timestamp": timestamp}).status_code == 422
    assert usage(api)["used"] == 0


def test_skew_boundary(api: TestClient) -> None:
    cast(FastAPI, api.app).dependency_overrides[utc_now] = lambda: datetime(
        2026, 11, 15, tzinfo=UTC
    )
    body = {**event(), "timestamp": "2026-11-15T00:01:00Z"}
    assert api.post("/v1/events", json=body).status_code == 201
    assert (
        api.post(
            "/v1/events",
            json={**body, "event_id": "late", "timestamp": "2026-11-15T00:01:00.000001Z"},
        ).status_code
        == 422
    )


def test_workspace_isolation_and_credentials(api: TestClient, demo_keys: dict[str, str]) -> None:
    assert api.post("/v1/events", json=event()).status_code == 201
    for field, value in (
        ("customer_id", "b_only"),
        ("meter_code", "b_jobs"),
        ("customer_id", "unknown"),
    ):
        assert api.post("/v1/events", json={**event("foreign"), field: value}).status_code == 404
        assert (
            api.get(
                "/v1/usage",
                params={
                    "customer_id": "c1",
                    "meter_code": "requests",
                    "month": "2026-11",
                    field: value,
                },
            ).status_code
            == 404
        )
    api.headers["X-API-Key"] = demo_keys["workspace_b"]
    assert usage(api)["used"] == 0
    assert api.post("/v1/events", json=event(quantity=8)).status_code == 201
    assert usage(api)["used"] == 8
    del api.headers["X-API-Key"]
    assert api.post("/v1/events", json=event()).status_code == 401
    assert (
        api.get(
            "/v1/usage", params={"customer_id": "c1", "meter_code": "requests", "month": "2026-11"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize("month", ["0000-01", "9999-01", "2026-12", "2026-13", "26-11"])
def test_invalid_reporting_month(api: TestClient, month: str) -> None:
    assert (
        api.get(
            "/v1/usage", params={"customer_id": "c1", "meter_code": "requests", "month": month}
        ).status_code
        == 422
    )


@pytest.mark.parametrize("changed", [False, True])
def test_concurrent_same_id_is_counted_once(
    api: TestClient, monkeypatch: pytest.MonkeyPatch, changed: bool
) -> None:
    barrier = Barrier(2)
    original = repository.find_event

    def synchronized_find(session: Session, workspace_id: UUID, event_id: str) -> UsageEvent | None:
        result = original(session, workspace_id, event_id)
        if result is None:
            barrier.wait(timeout=10)
        return result

    monkeypatch.setattr(repository, "find_event", synchronized_find)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(api.post, "/v1/events", json=event(quantity=q))
            for q in (5, 9 if changed else 5)
        ]
        results = [future.result() for future in futures]
    assert sorted(r.status_code for r in results) == ([201, 409] if changed else [200, 201])
    winner = next(r.json()["quantity"] for r in results if r.status_code == 201)
    assert usage(api)["used"] == winner


def test_uncertain_commit_returns_503_then_retry_resolves(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = Session.commit

    def uncertain_commit(session: Session) -> None:
        original(session)
        raise OperationalError("commit response lost", None, Exception())

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", uncertain_commit)
        response = api.post("/v1/events", json=event())
        assert response.status_code == 503
    assert api.post("/v1/events", json=event()).status_code == 200
    assert usage(api)["used"] == 5
