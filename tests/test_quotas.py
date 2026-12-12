from datetime import UTC, datetime
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from helpers import event, usage, validate_response
from sqlalchemy.dialects.postgresql import insert

from meterly.db import Database
from meterly.models import UsageEvent
from meterly.seed import DEMO_WORKSPACES
from meterly.services.metering import utc_now

pytestmark = pytest.mark.postgres
QUOTA_PATH = "/v1/quotas/c1/requests"
QUOTA_CONTRACT = "/v1/quotas/{customer_id}/{meter_code}"


def test_quota_can_be_set_updated_and_read(api: TestClient) -> None:
    for limit in (10, 20):
        expected = {"customer_id": "c1", "meter_code": "requests", "limit": limit}
        saved = api.put(QUOTA_PATH, json={"limit": limit})
        assert saved.status_code == 200
        assert saved.json() == expected
        validate_response(saved, QUOTA_CONTRACT, "put")

        current = api.get(QUOTA_PATH)
        assert current.status_code == 200
        assert current.json() == expected
        validate_response(current, QUOTA_CONTRACT, "get")
        assert api.get(QUOTA_PATH + "/status").json()["limit"] == limit


def test_quota_status_tracks_usage_without_blocking_events(api: TestClient) -> None:
    customer_id, meter_code = "new-client", "new-tasks"
    assert api.post("/v1/customers", json={"customer_id": customer_id}).status_code == 201
    assert (
        api.post("/v1/meters", json={"meter_code": meter_code, "unit": "task"}).status_code == 201
    )
    path = f"/v1/quotas/{customer_id}/{meter_code}"
    assert api.put(path, json={"limit": 10}).status_code == 200

    target = {"customer_id": customer_id, "meter_code": meter_code}
    first = {**event("first", 8), **target}
    assert api.post("/v1/events", json=first).status_code == 201
    assert api.post("/v1/events", json=first).status_code == 200
    for used, remaining, reached in ((8, 2, False), (10, 0, True), (13, 0, True)):
        if used != 8:
            body = {**event(f"event-{used}", 2 if used == 10 else 3), **target}
            assert api.post("/v1/events", json=body).status_code == 201
        status = api.get(path + "/status")
        assert status.status_code == 200
        assert status.json() == {
            **target,
            "period_start": "2026-11-01T00:00:00Z",
            "period_end": "2026-12-01T00:00:00Z",
            "status": "configured",
            "used": used,
            "limit": 10,
            "remaining": remaining,
            "reached": reached,
        }
        validate_response(status, QUOTA_CONTRACT + "/status", "get")
        assert usage(api, **target)["used"] == used


def test_missing_and_zero_limits_are_distinct(api: TestClient) -> None:
    missing = api.get(QUOTA_PATH)
    assert missing.status_code == 404
    validate_response(missing, QUOTA_CONTRACT, "get")
    assert api.post("/v1/events", json=event(quantity=5)).status_code == 201
    unconfigured = api.get(QUOTA_PATH + "/status")
    assert unconfigured.status_code == 200
    assert unconfigured.json() == {
        "customer_id": "c1",
        "meter_code": "requests",
        "period_start": "2026-11-01T00:00:00Z",
        "period_end": "2026-12-01T00:00:00Z",
        "status": "not_configured",
        "used": 5,
        "limit": None,
        "remaining": None,
        "reached": None,
    }
    validate_response(unconfigured, QUOTA_CONTRACT + "/status", "get")

    empty_path = "/v1/quotas/a_only/requests"
    assert api.put(empty_path, json={"limit": 0}).status_code == 200
    zero = api.get(empty_path + "/status")
    assert zero.status_code == 200
    assert zero.json()["status"] == "configured"
    assert zero.json()["used"] == zero.json()["limit"] == zero.json()["remaining"] == 0
    assert zero.json()["reached"] is True
    validate_response(zero, QUOTA_CONTRACT + "/status", "get")


@pytest.mark.parametrize("limit", [-1, 1.5, 1.0, True, "10", 9_007_199_254_740_992])
def test_invalid_limits_leave_previous_quota_unchanged(api: TestClient, limit: object) -> None:
    assert api.put(QUOTA_PATH, json={"limit": 10}).status_code == 200
    rejected = api.put(QUOTA_PATH, json={"limit": limit})
    assert rejected.status_code == 422
    validate_response(rejected, QUOTA_CONTRACT, "put")
    assert api.get(QUOTA_PATH).json()["limit"] == 10


def test_quota_limits_and_usage_are_workspace_scoped(
    api: TestClient, demo_keys: dict[str, str]
) -> None:
    other = {"X-API-Key": demo_keys["workspace_b"]}
    foreign = "/v1/quotas/a_only/a_jobs"
    assert api.put(foreign, json={"limit": 25}).status_code == 200
    for response, suffix, method in (
        (api.get(foreign, headers=other), "", "get"),
        (api.get(foreign + "/status", headers=other), "/status", "get"),
        (api.put(foreign, json={"limit": 90}, headers=other), "", "put"),
    ):
        assert response.status_code == 404
        validate_response(response, QUOTA_CONTRACT + suffix, method)
    assert api.get(foreign).json()["limit"] == 25

    assert api.put(QUOTA_PATH, json={"limit": 10}).status_code == 200
    assert api.put(QUOTA_PATH, json={"limit": 20}, headers=other).status_code == 200
    assert api.post("/v1/events", json=event()).status_code == 201
    first = api.get(QUOTA_PATH + "/status").json()
    second = api.get(QUOTA_PATH + "/status", headers=other).json()
    assert (first["limit"], first["used"]) == (10, 5)
    assert (second["limit"], second["used"]) == (20, 0)
    assert api.get(QUOTA_PATH + "/status", headers={"X-API-Key": "invalid"}).status_code == 401
    assert api.get("/v1/quotas/c1/_invalid/status").status_code == 422


def test_quota_usage_uses_utc_month_boundaries(
    api: TestClient, migrated_database: Database
) -> None:
    with migrated_database.sessions.begin() as session:
        for timestamp, quantity in (
            (datetime(2026, 10, 31, 23, 59, 59, tzinfo=UTC), 50),
            (datetime(2026, 11, 1, tzinfo=UTC), 7),
            (datetime(2026, 12, 1, tzinfo=UTC), 11),
        ):
            session.execute(
                insert(UsageEvent).values(
                    workspace_id=DEMO_WORKSPACES["workspace_a"],
                    customer_id="c1",
                    meter_code="requests",
                    event_id=f"boundary-{quantity}",
                    quantity=quantity,
                    occurred_at=timestamp,
                )
            )
    assert api.put(QUOTA_PATH, json={"limit": 10}).status_code == 200
    assert api.get(QUOTA_PATH + "/status").json()["used"] == 7

    app = cast(FastAPI, api.app)
    app.dependency_overrides[utc_now] = lambda: datetime(2026, 12, 1, tzinfo=UTC)
    december = api.get(QUOTA_PATH + "/status").json()
    assert december["period_start"] == "2026-12-01T00:00:00Z"
    assert december["period_end"] == "2027-01-01T00:00:00Z"
    assert (december["limit"], december["used"], december["reached"]) == (10, 11, True)
