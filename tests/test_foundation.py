import io
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from meterly.demo_keys import load_keys, prepare_keys
from meterly.middleware import BODY_LIMIT, logger
from meterly.schemas import EventInput


def test_health_is_public_and_runtime_contract_matches_openapi(
    client: TestClient,
) -> None:
    response = client.get("/health", headers={"X-Request-ID": "untrusted"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    UUID(response.headers["X-Request-ID"])
    schema = client.get("/openapi.json").json()
    contract = yaml.safe_load(Path("api/openapi.yaml").read_text(encoding="utf-8"))
    assert schema["paths"].keys() == contract["paths"].keys()
    http_methods = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
    for path, operations in contract["paths"].items():
        documented_methods = operations.keys() & http_methods
        assert schema["paths"][path].keys() & http_methods == documented_methods, path
        for method in documented_methods:
            documented = operations[method]
            implemented = schema["paths"][path][method]
            assert implemented["operationId"] == documented["operationId"]
            assert implemented["responses"].keys() == documented["responses"].keys(), (method, path)
            assert implemented.get("security", schema.get("security", [])) == documented.get(
                "security", contract.get("security", [])
            ), (method, path)


@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/ready", 503, "service_unavailable"),
        ("/_test/db-error", 503, "service_unavailable"),
        ("/_test/pool-timeout", 503, "service_unavailable"),
        ("/_test/crash/customer-secret", 500, "internal_error"),
        ("/absent", 404, "not_found"),
        ("/_test/auth", 401, "invalid_api_key"),
    ],
)
def test_errors_are_sanitized_and_correlated(
    client: TestClient,
    path: str,
    status: int,
    code: str,
) -> None:
    response = client.get(path)
    assert response.status_code == status, response.text
    assert set(response.json()) == {"error", "message", "request_id"}
    assert response.json()["error"] == code
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    UUID(response.headers["X-Request-ID"])
    assert "sensitive" not in response.text
    assert "customer-secret" not in response.text
    if status == 401:
        assert response.headers["WWW-Authenticate"] == 'APIKey realm="Meterly"'


@pytest.mark.parametrize("quantity", [0, -1, 1_000_000_001, True, False, "5", 5.0, None])
def test_quantity_is_a_strict_bounded_integer(
    client: TestClient,
    event_body: dict[str, object],
    quantity: object,
) -> None:
    event_body["quantity"] = quantity
    response = client.post("/_test/input", json=event_body)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-11-30T10:00:00",
        "2026-11-30T10:00:00.1234567Z",
        1234,
        "2026-11-30T10:00:60Z",
        "2026-11-30T10:00:00+01:60",
        "2026-02-30T00:00:00Z",
    ],
)
def test_invalid_timestamps_are_rejected(event_body: dict[str, object], timestamp: object) -> None:
    event_body["timestamp"] = timestamp
    with pytest.raises(ValidationError):
        EventInput.model_validate(event_body)


def test_timestamp_normalizes_to_utc_without_losing_precision(
    event_body: dict[str, object],
) -> None:
    event_body["timestamp"] = "2026-11-30T10:00:00.123456+08:00"
    event = EventInput.model_validate(event_body)
    assert event.timestamp == datetime(2026, 11, 30, 2, 0, 0, 123456, tzinfo=UTC)
    event_body["workspace_id"] = "caller-supplied"
    with pytest.raises(ValidationError):
        EventInput.model_validate(event_body)


@pytest.mark.parametrize("identifier", ["", "a" * 129, "_x", "a/b", "клиент", "a\n"])
def test_identifiers_follow_contract(event_body: dict[str, object], identifier: str) -> None:
    event_body["customer_id"] = identifier
    with pytest.raises(ValidationError):
        EventInput.model_validate(event_body)


def test_json_media_type_malformed_json_and_size_limits(client: TestClient) -> None:
    assert client.post("/_test/input", content="plain text").status_code == 415
    malformed = client.post(
        "/_test/input", content="{", headers={"Content-Type": "application/json"}
    )
    assert malformed.status_code == 422
    invalid_encoding = client.post(
        "/_test/input", content=b"\xff", headers={"Content-Type": "application/json"}
    )
    assert invalid_encoding.status_code == 422
    oversized = client.post(
        "/_test/input",
        content=b"x" * (BODY_LIMIT + 1),
        headers={
            "Content-Type": "application/json",
        },
    )
    assert oversized.status_code == 413
    # A streamed request has no Content-Length. Limit actual bytes as well.
    streamed = client.post(
        "/_test/input",
        content=iter([b"x" * BODY_LIMIT, b"x"]),
        headers={
            "Content-Type": "application/json",
        },
    )
    assert streamed.status_code == 413
    assert streamed.json()["request_id"] == streamed.headers["X-Request-ID"]


def test_request_log_has_outcome_and_duration_without_sensitive_values(client: TestClient) -> None:
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    logger.addHandler(handler)
    try:
        response = client.get(
            "/_test/crash/customer-secret?key=query-secret",
            headers={
                "X-API-Key": "header-secret",
            },
        )
    finally:
        logger.removeHandler(handler)
    record = json.loads(output.getvalue())
    assert record["request_id"] == response.headers["X-Request-ID"]
    assert record["status"] == 500
    assert record["duration_ms"] >= 0
    assert record["operation"] == "/_test/crash/{sensitive_id}"
    assert not any(
        secret in output.getvalue()
        for secret in (
            "customer-secret",
            "query-secret",
            "header-secret",
        )
    )


def test_demo_key_generation_preserves_existing_credentials(tmp_path: Path) -> None:
    keys_file = tmp_path / "keys.json"
    prepare_keys(keys_file)
    original = keys_file.read_bytes()
    keys = load_keys(keys_file)
    assert keys["workspace_a"] != keys["workspace_b"]
    prepare_keys(keys_file)
    assert keys_file.read_bytes() == original
    keys_file.write_text('{"workspace_a": "short", "workspace_b": "short"}', encoding="utf-8")
    with pytest.raises(ValueError):
        prepare_keys(keys_file)
