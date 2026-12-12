"""Shared inputs and assertions for the metering API tests."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import yaml
from fastapi.testclient import TestClient
from httpx import Response
from jsonschema import Draft202012Validator, FormatChecker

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


def validate_response(response: Response, path: str, method: str) -> None:
    contract = yaml.safe_load(Path("api/openapi.yaml").read_text(encoding="utf-8"))
    expected = contract["paths"][path][method]["responses"][str(response.status_code)]
    if "$ref" in expected:
        expected = contract["components"]["responses"][expected["$ref"].split("/")[-1]]
    schema = {
        **expected["content"]["application/json"]["schema"],
        "components": contract["components"],
    }
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(response.json())
    UUID(response.headers["X-Request-ID"])
    if response.status_code >= 400:
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
