"""Shared inputs and assertions for the metering API tests."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

NOW = datetime(2026, 11, 30, 23, 59, 30, tzinfo=UTC)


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
