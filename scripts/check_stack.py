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

    def request(path: str) -> tuple[int, dict[str, object]]:
        req = urllib.request.Request(base + path, headers={"X-API-Key": keys["workspace_a"]})
        try:
            response = urllib.request.urlopen(req, timeout=8)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, dict(json.load(response))

    def wait_ready() -> None:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                if request("/ready")[0] == 200:
                    return
            except OSError:
                pass
            time.sleep(0.5)
        raise RuntimeError("Isolated stack did not become ready")

    with tempfile.TemporaryDirectory(prefix="stack-", dir=local) as directory:
        folder = Path(directory)
        keys = {label: secrets.token_urlsafe(32) for label in ("workspace_a", "workspace_b")}
        key_file = folder / "keys.json"
        key_file.write_text(json.dumps(keys), encoding="utf-8")
        override = folder / "compose.yaml"
        override.write_text(
            "services:\n"
            f"  api:\n    image: {json.dumps(args.image)}\n"
            f'    ports: !override ["127.0.0.1:{args.port}:8000"]\n'
            f"  migrate:\n    image: {json.dumps(args.image)}\n"
            f"  seed:\n    image: {json.dumps(args.image)}\n"
            "    volumes: !override\n      - type: bind\n"
            f"        source: {json.dumps(key_file.as_posix())}\n"
            "        target: /run/meterly/demo-keys.json\n        read_only: true\n",
            encoding="utf-8",
        )
        compose = [
            "docker",
            "compose",
            "-p",
            project,
            "-f",
            str(root / "compose.yaml"),
            "-f",
            str(override),
        ]

        def run(*arguments: str) -> None:
            subprocess.run([*compose, *arguments], cwd=root, env=environment, check=True)

        try:
            run("up", "--no-build", "-d", "--wait")
            run("run", "--rm", "--no-deps", "seed")
            run("run", "--rm", "--no-deps", "seed")
            subprocess.run(
                [sys.executable, str(root / "scripts/smoke_api.py"), "--base-url", base],
                env={**environment, "METERLY_API_KEY": keys["workspace_a"]},
                check=True,
            )
            month = datetime.now(UTC).strftime("%Y-%m")
            query = f"/v1/usage?customer_id=c1&meter_code=requests&month={month}"
            before = request(query)
            run("restart", "db", "api")
            wait_ready()
            assert request(query) == before, "Acknowledged usage changed after restart"
            run("stop", "db")
            assert request("/health")[0] == 200
            assert request("/ready")[0] == 503
            assert request(query)[0] == 503
            print(
                "Compose smoke, repeatable seed, restart persistence and DB outage checks passed."
            )
        finally:
            # Only this randomly named test project and its disposable volume are removed.
            run("down", "--volumes", "--remove-orphans")


if __name__ == "__main__":
    main()
