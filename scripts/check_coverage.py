"""Enforce the CP3 line coverage thresholds using the coverage.py JSON report."""

import argparse
import json
from pathlib import Path


def meets_threshold(scope: str, covered: int, total: int, minimum: int) -> bool:
    if total == 0:
        print(f"{scope}: no executable lines in the coverage report")
        return False
    passed = covered * 100 >= total * minimum
    print(f"{scope}: {covered}/{total} lines ({covered / total:.2%}), minimum {minimum}%")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))

    application = report["totals"]
    application_passed = meets_threshold(
        "Application", application["covered_lines"], application["num_statements"], 70
    )
    services = [
        entry["summary"]
        for path, entry in report["files"].items()
        if path.replace("\\", "/").startswith("src/meterly/services/")
    ]
    services_passed = meets_threshold(
        "Business logic (services)",
        sum(summary["covered_lines"] for summary in services),
        sum(summary["num_statements"] for summary in services),
        80,
    )
    return 0 if application_passed and services_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
