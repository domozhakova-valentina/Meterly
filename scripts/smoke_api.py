"""Check usage accounting; --full also exercises registration and monthly quotas."""

import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from uuid import uuid4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    key = os.environ.get("METERLY_API_KEY")
    if not key:
        parser.error("Set METERLY_API_KEY to the provisioned local demo key.")
    base = args.base_url.rstrip("/")
    address = urllib.parse.urlparse(base)
    if address.scheme != "https" and address.hostname not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("Use HTTPS for non-local addresses.")

    def call(method, path, expected, body=None, authenticated=True):
        headers = {"Accept": "application/json"}
        if authenticated:
            headers["X-API-Key"] = key
        raw = None
        if body is not None:
            raw = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(base + path, data=raw, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                code, data = response.status, json.load(response)
        except urllib.error.HTTPError as response:
            code, data = response.code, json.load(response)
        if code != expected:
            raise RuntimeError(f"{method} {path}: expected {expected}, got {code}: {data}")
        print(f"{method} {path}: {code}")
        return data

    def check(condition, message):
        if not condition:
            raise RuntimeError(message)

    call("GET", "/health", 200, authenticated=False)
    call("GET", "/ready", 200, authenticated=False)
    now = datetime.now(UTC)
    month = now.strftime("%Y-%m")
    customer_id, meter_code = "c1", "requests"
    quantity = 5
    if args.full:
        suffix = uuid4().hex
        customer_id, meter_code = f"smoke-customer-{suffix}", f"smoke-meter-{suffix}"
        customer = {"customer_id": customer_id}
        meter = {"meter_code": meter_code, "unit": "request"}
        check(call("POST", "/v1/customers", 201, customer) == customer, "Wrong created customer")
        check(call("POST", "/v1/meters", 201, meter) == meter, "Wrong created meter")
        check(call("GET", f"/v1/customers/{customer_id}", 200) == customer, "Wrong customer")
        check(call("GET", f"/v1/meters/{meter_code}", 200) == meter, "Wrong meter")
        quantity = 8
    query = "/v1/usage?" + urllib.parse.urlencode(
        {"customer_id": customer_id, "meter_code": meter_code, "month": month}
    )
    call("GET", query, 401, authenticated=False)
    before = call("GET", query, 200)["used"]
    event = {
        "event_id": str(uuid4()),
        "customer_id": customer_id,
        "meter_code": meter_code,
        "quantity": quantity,
        "timestamp": now.isoformat().replace("+00:00", "Z"),
    }
    check(call("POST", "/v1/events", 201, event)["status"] == "accepted", "Wrong acceptance status")
    check(
        call("POST", "/v1/events", 200, event)["status"] == "already_accepted",
        "Wrong replay status",
    )
    check(
        call("POST", "/v1/events", 409, {**event, "quantity": 9})["error"] == "event_id_conflict",
        "Wrong conflict code",
    )
    call("POST", "/v1/events", 422, {**event, "event_id": str(uuid4()), "quantity": 0})
    after = call("GET", query, 200)
    check(after["used"] == before + quantity, "Unexpected usage change (use isolated workspace)")
    check(
        sum(item["quantity"] for item in after["events"]) == after["used"],
        "Breakdown does not reconcile",
    )
    check(
        sum(item["event_id"] == event["event_id"] for item in after["events"]) == 1,
        "Missing or duplicate accepted event",
    )
    if args.full:
        path = f"/v1/quotas/{customer_id}/{meter_code}"
        status = call("GET", path + "/status", 200)
        check(status["status"] == "not_configured" and status["used"] == 8, "Wrong missing quota")
        call("PUT", path, 200, {"limit": 10})
        check(call("GET", path, 200)["limit"] == 10, "Wrong stored limit")
        status = call("GET", path + "/status", 200)
        check(
            status["used"] == 8 and status["remaining"] == 2 and status["reached"] is False,
            "Wrong below-limit status",
        )
        for added, expected_used in ((2, 10), (3, 13)):
            call("POST", "/v1/events", 201, {**event, "event_id": str(uuid4()), "quantity": added})
            status = call("GET", path + "/status", 200)
            check(
                status["used"] == expected_used
                and status["remaining"] == 0
                and status["reached"] is True,
                "Wrong reached-limit status",
            )
    print("Smoke checks passed for the requested scenario.")


if __name__ == "__main__":
    main()
