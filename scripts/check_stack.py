"""Check an isolated Compose stack; preserve the developer's running service and data."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


def request(base: str, key: str, path: str) -> tuple[int, dict[str, object]]:
    req = urllib.request.Request(base + path, headers={"X-API-Key": key})
    try:
        response = urllib.request.urlopen(req, timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, dict(json.load(response))


def wait_ready(base: str, key: str) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if request(base, key, "/ready")[0] == 200:
                return
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError("Isolated stack did not become ready")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="meterly:quality")
    parser.add_argument("--port", type=int, default=18001)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    local = root / ".local"
    local.mkdir(exist_ok=True)
    project = f"meterly-verify-{uuid4().hex[:8]}"
    environment = {**os.environ, "POSTGRES_PASSWORD": secrets.token_hex(32)}
    base = f"http://127.0.0.1:{args.port}"

    with tempfile.TemporaryDirectory(prefix="stack-", dir=local) as directory:
        folder = Path(directory).resolve()
        folder.relative_to(local.resolve())  # Cleanup must stay inside this project's .local.
        keys = {label: secrets.token_urlsafe(32) for label in ("workspace_a", "workspace_b")}
        key_file = folder / "keys.json"
        key_file.write_text(json.dumps(keys), encoding="utf-8")
        environment.update(
            METERLY_VERIFY_IMAGE=args.image,
            METERLY_VERIFY_PORT=str(args.port),
            METERLY_VERIFY_KEYS=key_file.as_posix(),
        )
        compose = [
            "docker",
            "compose",
            "-p",
            project,
            "-f",
            str(root / "compose.yaml"),
            "-f",
            str(root / "deploy/compose.verify.yaml"),
        ]

        def run(*arguments: str) -> None:
            subprocess.run([*compose, *arguments], cwd=root, env=environment, check=True)

        try:
            run("up", "--no-build", "-d", "--wait", "--wait-timeout", "90")
            run("run", "--rm", "--no-deps", "seed")
            run("run", "--rm", "--no-deps", "seed")
            smoke = [sys.executable, str(root / "scripts/smoke_api.py"), "--base-url", base]
            smoke_environment = {**environment, "METERLY_API_KEY": keys["workspace_a"]}
            subprocess.run(smoke, env=smoke_environment, check=True)
            subprocess.run([*smoke, "--full"], env=smoke_environment, check=True)
            month = datetime.now(UTC).strftime("%Y-%m")
            query = f"/v1/usage?customer_id=c1&meter_code=requests&month={month}"
            key = keys["workspace_a"]
            before = request(base, key, query)
            run("restart", "db", "api")
            wait_ready(base, key)
            if request(base, key, query) != before:
                raise RuntimeError("Acknowledged usage changed after restart")
            run("stop", "db")
            for path, expected in (("/health", 200), ("/ready", 503), (query, 503)):
                if request(base, key, path)[0] != expected:
                    raise RuntimeError(f"Unexpected HTTP status for {path}; expected {expected}")
            print(
                "Compose smoke, repeatable seed, restart persistence and DB outage checks passed."
            )
        finally:
            # Only this randomly named test project and its disposable volume are removed.
            run("down", "--volumes", "--remove-orphans")


if __name__ == "__main__":
    main()
