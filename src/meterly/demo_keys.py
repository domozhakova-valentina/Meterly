"""Generate local credentials using only the Python standard library."""

import argparse
import json
import os
import secrets
from pathlib import Path

DEFAULT_KEYS_FILE = Path(".local/demo-keys.json")
WORKSPACE_LABELS = ("workspace_a", "workspace_b")


def load_keys(path: Path) -> dict[str, str]:
    if path.stat().st_size > 4096:
        raise ValueError("Invalid demo credentials file")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or set(data) != set(WORKSPACE_LABELS)
        or any(not isinstance(v, str) or not 43 <= len(v) <= 128 for v in data.values())
        or len(set(data.values())) != 2
    ):
        raise ValueError("Expected two distinct locally generated demo keys")
    return {label: data[label] for label in WORKSPACE_LABELS}


def prepare_keys(path: Path) -> None:
    if path.exists():
        load_keys(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = {label: secrets.token_urlsafe(32) for label in WORKSPACE_LABELS}
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(keys, stream)
        stream.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare local demo credentials without printing keys"
    )
    parser.add_argument("--keys-file", type=Path, default=DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    try:
        prepare_keys(args.keys_file)
    except (OSError, ValueError):
        parser.exit(
            1, "Could not prepare demo credentials; check the local file and permissions.\n"
        )
    print("Demo credentials ready in the local file; existing keys were preserved.")


if __name__ == "__main__":
    main()
