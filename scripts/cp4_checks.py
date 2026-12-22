"""Run CP4 reliability, access, operations and recovery checks on a disposable stack."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from check_stack import wait_ready

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def call(base, key, method, path, expected, body=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-API-Key"] = key
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        accepted = expected if isinstance(expected, tuple) else (expected,)
        require(
            response.status in accepted, f"{method} {path}: {response.status}, expected {accepted}"
        )
        return json.load(response), response.headers.get("X-Request-ID")


def docker(*args, env=None):
    return subprocess.check_output(["docker", *args], env=env, text=True, encoding="utf-8").strip()


def save(folder, name, data):
    (folder / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def fingerprint(container):
    tables = ("workspaces", "customers", "meters", "quotas", "usage_events")
    result = {}
    for table in tables:
        query = (
            f"SELECT count(*), md5(COALESCE(string_agg(to_jsonb(t)::text, E'\\n' "
            f"ORDER BY to_jsonb(t)::text), '')) FROM {table} AS t;"
        )
        result[table] = docker(
            "exec",
            container,
            "psql",
            "-U",
            "meterly",
            "-d",
            "meterly",
            "-At",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            query,
        )
    return result


def check_reliability(base, key, folder, timestamp):
    customer, meter = "cp4-recovery", "cp4-requests"
    call(base, key, "POST", "/v1/customers", 201, {"customer_id": customer})
    call(base, key, "POST", "/v1/meters", 201, {"meter_code": meter, "unit": "request"})
    quota = f"/v1/quotas/{customer}/{meter}"
    call(base, key, "PUT", quota, 200, {"limit": 1500})
    query = f"/v1/usage?customer_id={customer}&meter_code={meter}&month={timestamp[:7]}"

    def event(number):
        return {
            "event_id": f"cp4-{number}",
            "customer_id": customer,
            "meter_code": meter,
            "quantity": 1,
            "timestamp": timestamp,
        }

    call(base, key, "POST", "/v1/events", 201, event(0))
    for _ in range(1000):
        body, _ = call(base, key, "POST", "/v1/events", 200, event(0))
        require(body["status"] == "already_accepted", "Replay was counted again")
    print("1,000 identical retries passed", flush=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        for number in range(1, 101):
            # Let both workers submit the same ID at the same time.
            gate = threading.Barrier(2)

            def submit(gate=gate, number=number):
                gate.wait()
                body, _ = call(base, key, "POST", "/v1/events", (200, 201), event(number))
                return body["status"]

            first = pool.submit(submit)
            second = pool.submit(submit)
            require(
                sorted([first.result(), second.result()]) == ["accepted", "already_accepted"],
                "Bad concurrent replay",
            )
    print("100 concurrent same-ID pairs passed", flush=True)
    for number in range(101, 1000):
        call(base, key, "POST", "/v1/events", 201, event(number))

    report, _ = call(base, key, "GET", query, 200)
    require(report["used"] == 1000, "Wrong usage total")
    require(
        {entry["event_id"] for entry in report["events"]} == {f"cp4-{n}" for n in range(1000)}
        and len(report["events"]) == 1000
        and all(entry["quantity"] == 1 for entry in report["events"]),
        "Acknowledged event IDs or quantities differ",
    )
    quota_body, _ = call(base, key, "GET", quota + "/status", 200)
    require(quota_body["remaining"] == 500 and quota_body["used"] == 1000, "Wrong quota")
    save(folder, "rel-01.json", {"retries": 1000, "concurrent_pairs": 100, "report": report})
    return query, quota + "/status", report, quota_body


def check_access(base, keys, timestamp, folder):
    a, b = keys["workspace_a"], keys["workspace_b"]
    quota = "/v1/quotas/a_only/a_jobs"
    shared_quota = "/v1/quotas/c1/requests"
    shared_event = {
        "event_id": "shared-1",
        "customer_id": "c1",
        "meter_code": "requests",
        "quantity": 3,
        "timestamp": timestamp,
    }
    shared_usage = f"/v1/usage?customer_id=c1&meter_code=requests&month={timestamp[:7]}"
    own_usage = f"/v1/usage?customer_id=a_only&meter_code=a_jobs&month={timestamp[:7]}"
    call(base, a, "PUT", quota, 200, {"limit": 10})
    call(base, a, "PUT", shared_quota, 200, {"limit": 20})
    call(base, b, "PUT", shared_quota, 200, {"limit": 30})
    call(base, a, "POST", "/v1/events", 201, shared_event)
    call(base, b, "POST", "/v1/events", 201, {**shared_event, "quantity": 7})
    own_event = {
        **shared_event,
        "event_id": "own-1",
        "customer_id": "a_only",
        "meter_code": "a_jobs",
    }
    call(base, a, "POST", "/v1/events", 201, own_event)
    cases = [
        ("GET", "/v1/customers/a_only", None),
        ("GET", "/v1/meters/a_jobs", None),
        ("GET", own_usage, None),
        ("POST", "/v1/events", {**own_event, "event_id": "foreign-1"}),
        ("POST", "/v1/events", {**own_event, "event_id": "foreign-2", "customer_id": "c1"}),
        ("POST", "/v1/events", {**own_event, "event_id": "foreign-3", "meter_code": "requests"}),
        ("GET", quota, None),
        ("GET", quota + "/status", None),
        ("PUT", quota, {"limit": 1}),
    ]
    for method, path, body in cases:
        call(base, b, method, path, 404, body)
    protected = [
        ("POST", "/v1/customers", {"customer_id": "unauth"}),
        ("POST", "/v1/meters", {"meter_code": "unauth", "unit": "request"}),
        ("GET", "/v1/customers/c1", None),
        ("GET", "/v1/meters/requests", None),
        ("GET", shared_usage, None),
        ("POST", "/v1/events", shared_event),
        ("GET", shared_quota, None),
        ("GET", shared_quota + "/status", None),
        ("PUT", shared_quota, {"limit": 0}),
    ]
    for key in (None, "cp4-invalid-key"):
        for method, path, body in protected:
            call(base, key, method, path, 401, body)
    for key, expected_used, limit in ((a, 3, 20), (b, 7, 30)):
        usage, _ = call(base, key, "GET", shared_usage, 200)
        status, _ = call(base, key, "GET", shared_quota + "/status", 200)
        require(usage["used"] == expected_used and status["limit"] == limit, "Tenant leak")
    before, _ = call(base, a, "GET", own_usage, 200)
    for quantity in (0, -1, 1.5):
        call(
            base,
            a,
            "POST",
            "/v1/events",
            422,
            {**own_event, "event_id": f"bad-{quantity}", "quantity": quantity},
        )
    for bad_time in (
        "2000-01-01T00:00:00Z",
        (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
    ):
        call(
            base,
            a,
            "POST",
            "/v1/events",
            422,
            {**own_event, "event_id": "bad-time", "timestamp": bad_time},
        )
    for limit in (-1, 1.5):
        call(base, a, "PUT", quota, 422, {"limit": limit})
    after, _ = call(base, a, "GET", own_usage, 200)
    current, _ = call(base, a, "GET", quota, 200)
    require(
        before == after and before["used"] == 3 and current["limit"] == 10,
        "Invalid write changed state",
    )
    save(
        folder,
        "sec-01.json",
        {
            "foreign_cases": len(cases),
            "invalid_or_missing_key_cases": len(protected) * 2,
            "shared_usage": [3, 7],
            "unauthorized_successes": 0,
        },
    )
    save(
        folder,
        "rel-02-invalid.json",
        {"invalid_cases": 7, "usage_unchanged": True, "quota_unchanged": True},
    )


def check_logs(base, key, api, folder, keys):
    expected = {}
    for number in range(100):
        status = 200 if number % 2 == 0 else 401
        _, request_id = call(
            base, key if status == 200 else None, "GET", "/v1/customers/c1", status
        )
        require(request_id and request_id not in expected, "Missing or duplicate request ID")
        expected[request_id] = status
    logs = subprocess.check_output(
        ["docker", "logs", api], stderr=subprocess.STDOUT, text=True, encoding="utf-8"
    )
    require(not any(key in logs for key in keys.values()), "Demo credential found in logs")
    found = {}
    for line in logs.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("request_id") in expected:
            found[row["request_id"]] = row
    require(len(found) == 100, "Some sampled request logs are missing")
    for request_id, status in expected.items():
        row = found[request_id]
        require(
            row["status"] == status
            and row["duration_ms"] >= 0
            and row["operation"]
            and row["method"] == "GET",
            "Incorrect request log",
        )
    save(folder, "obs-01.json", {"matched_requests": len(found), "records": list(found.values())})


def restore_backup(db, folder, name, environment):
    snapshot = folder / "backup.dump"
    started_backup = datetime.now(UTC)
    docker("exec", db, "pg_dump", "-U", "meterly", "-d", "meterly", "-Fc", "-f", "/tmp/cp4.dump")
    docker("cp", f"{db}:/tmp/cp4.dump", str(snapshot))
    original = fingerprint(db)
    started = time.monotonic()
    restore = name + "-restore"
    docker(
        "run",
        "-d",
        "--rm",
        "--name",
        restore,
        "-e",
        "POSTGRES_PASSWORD",
        "-e",
        "POSTGRES_USER=meterly",
        "-e",
        "POSTGRES_DB=meterly",
        "postgres:17.7-bookworm",
        env=environment,
    )
    try:
        deadline = time.monotonic() + 60
        while True:
            readiness = subprocess.run(
                [
                    "docker",
                    "exec",
                    restore,
                    "pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "meterly",
                    "-d",
                    "meterly",
                ],
                capture_output=True,
            )
            if readiness.returncode == 0:
                break
            require(time.monotonic() < deadline, "Restore database did not start")
            time.sleep(1)
        docker("cp", str(snapshot), f"{restore}:/tmp/cp4.dump")
        docker(
            "exec",
            restore,
            "pg_restore",
            "-U",
            "meterly",
            "-d",
            "meterly",
            "--exit-on-error",
            "/tmp/cp4.dump",
        )
        recovered = fingerprint(restore)
        elapsed = round(time.monotonic() - started, 3)
        save(
            folder,
            "data-01.json",
            {
                "source": original,
                "restored": recovered,
                "restore_seconds": elapsed,
                "backup_started": started_backup.isoformat(),
                "backup_age_seconds": (datetime.now(UTC) - started_backup).total_seconds(),
                "snapshot_bytes": snapshot.stat().st_size,
            },
        )
        require(original == recovered and elapsed <= 600, "Recovery target failed")
    finally:
        docker("stop", restore)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--port", type=int, default=18021)
    args = parser.parse_args()
    name = f"meterly-cp4-{uuid4().hex[:8]}"
    folder = ROOT / ".local" / name
    folder.mkdir(parents=True)
    keys = {label: secrets.token_urlsafe(32) for label in ("workspace_a", "workspace_b")}
    key_file = folder / "keys.json"
    key_file.write_text(json.dumps(keys), encoding="utf-8")
    environment = {
        **os.environ,
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "METERLY_VERIFY_IMAGE": args.image,
        "METERLY_VERIFY_PORT": str(args.port),
        "METERLY_VERIFY_KEYS": key_file.as_posix(),
    }
    compose = [
        "docker",
        "compose",
        "-p",
        name,
        "-f",
        str(ROOT / "compose.yaml"),
        "-f",
        str(ROOT / "deploy/compose.verify.yaml"),
    ]
    base = f"http://127.0.0.1:{args.port}"
    key = keys["workspace_a"]
    print(f"Evidence folder: {folder}", flush=True)
    started = datetime.now(UTC)
    save(
        folder,
        "environment.json",
        {"image": args.image, "started": started.isoformat(), "project": name, "port": args.port},
    )

    def run(*arguments):
        subprocess.run([*compose, *arguments], cwd=ROOT, env=environment, check=True)

    def container(service):
        return subprocess.check_output(
            [*compose, "ps", "-q", service], env=environment, text=True
        ).strip()

    try:
        run("up", "-d", "--no-build", "--wait", "--wait-timeout", "90")
        run("run", "--rm", "--no-deps", "seed")
        run("run", "--rm", "--no-deps", "seed")
        timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        sample_started = time.monotonic()
        smoke = subprocess.check_output(
            [sys.executable, str(ROOT / "scripts/smoke_api.py"), "--base-url", base, "--full"],
            env={**environment, "METERLY_API_KEY": key},
            text=True,
        )
        (folder / "smoke.txt").write_text(smoke, encoding="utf-8")
        save(
            folder,
            "timed-sample.json",
            {"seconds": time.monotonic() - sample_started, "status": "PASS"},
        )
        check_access(base, keys, timestamp, folder)
        query, quota, report, quota_body = check_reliability(base, key, folder, timestamp)
        db, api = container("db"), container("api")
        db_count = docker(
            "exec",
            db,
            "psql",
            "-U",
            "meterly",
            "-d",
            "meterly",
            "-At",
            "-c",
            "SELECT count(*), sum(quantity) FROM usage_events WHERE customer_id='cp4-recovery';",
        )
        require(db_count == "1000|1000", "Database reconciliation failed")
        (folder / "db-reconciliation.txt").write_text(db_count + "\n", encoding="utf-8")
        check_logs(base, key, api, folder, keys)
        run("restart", "db", "api")
        wait_ready(base, key)
        require(call(base, key, "GET", query, 200)[0] == report, "Events changed after restart")
        require(call(base, key, "GET", quota, 200)[0] == quota_body, "Quota changed after restart")
        save(folder, "restart.json", {"events": 1000, "quota_preserved": True})
        restore_backup(db, folder, name, environment)
        run("stop", "db")
        try:
            for path, status in (("/health", 200), ("/ready", 503), (query, 503)):
                call(base, key, "GET", path, status)
        finally:
            run("start", "db")
        wait_ready(base, key)
        require(call(base, key, "GET", query, 200)[0] == report, "Usage changed after outage")
        save(
            folder,
            "rel-02-outage.json",
            {"health": 200, "ready": 503, "usage": 503, "recovered": True},
        )
        print("CP4 operational and recovery checks passed.", flush=True)
    finally:
        run("down", "--volumes", "--remove-orphans")
        key_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
