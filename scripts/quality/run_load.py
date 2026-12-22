"""Run the CP4 benchmark against an existing, freshly seeded local performance stack."""

import argparse
import json
import re
import subprocess
import threading
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, encoding="utf-8").strip()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run_logged(args, log):
    with (
        log.open("w", encoding="utf-8") as output,
        subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as process,
    ):
        for line in process.stdout:
            print(line, end="", flush=True)
            output.write(line)
        return process.wait()


def sample_resources(ids, path, stop, errors):
    try:
        with path.open("w", encoding="utf-8") as output:
            while not stop.is_set():
                rows = docker("stats", "--no-stream", "--format", "{{json .}}", *ids)
                containers = [json.loads(row) for row in rows.splitlines()]
                point = {"utc": datetime.now(UTC).isoformat(), "containers": containers}
                output.write(json.dumps(point) + "\n")
                output.flush()
                stop.wait(5)
    except Exception as error:
        errors.append(str(error))


def memory_mib(value):
    amount, unit = re.match(r"\s*([\d.]+)\s*(B|KiB|MiB|GiB|TiB)\s*/", value).groups()
    return float(amount) * 1024 ** (["B", "KiB", "MiB", "GiB", "TiB"].index(unit) - 2)


def resource_peaks(path, project):
    peaks = Counter()
    timestamps = []
    for line in path.read_text(encoding="utf-8").splitlines():
        point = json.loads(line)
        rows = {row["Name"]: row for row in point["containers"]}
        if not all(f"{project}-{service}-1" in rows for service in ("api", "db")):
            continue
        sample = {}
        for service in ("api", "db"):
            row = rows[f"{project}-{service}-1"]
            sample[f"{service}_cpu_percent"] = float(row["CPUPerc"].rstrip("%"))
            sample[f"{service}_memory_mib"] = memory_mib(row["MemUsage"])
        for metric in ("cpu_percent", "memory_mib"):
            sample[f"combined_{metric}"] = sample[f"api_{metric}"] + sample[f"db_{metric}"]
        for key, value in sample.items():
            peaks[key] = max(peaks[key], value)
        timestamps.append(point["utc"])
    if not timestamps:
        raise RuntimeError("No complete resource samples")
    return {
        "samples": len(timestamps),
        "first_sample": timestamps[0],
        "last_sample": timestamps[-1],
        "peaks": dict(peaks),
    }


def summarize_metrics(path):
    statuses = Counter()
    unexpected = Counter()
    durations = {"ingest": [], "usage": [], "quota": []}
    counts = Counter()
    first_request = None
    last_request = None
    with path.open(encoding="utf-8") as source:
        for line in source:
            item = json.loads(line)
            if item["type"] != "Point":
                continue
            data = item["data"]
            metric = item["metric"]
            tags = data.get("tags", {})
            if metric == "http_reqs":
                timestamp = datetime.fromisoformat(data["time"])
                if first_request is None or timestamp < first_request:
                    first_request = timestamp
                if last_request is None or timestamp > last_request:
                    last_request = timestamp
                status = tags.get("status", "0")
                scenario = tags["scenario"]
                statuses[status] += data["value"]
                counts[scenario] += data["value"]
                expected = "201" if scenario == "ingest" else "200"
                if status != expected and not status.startswith("5"):
                    unexpected[scenario] += data["value"]
            elif metric == "meterly_success_ms":
                durations[tags["operation"]].append(data["value"])
            elif metric == "dropped_iterations":
                counts["dropped"] += data["value"]
    p95 = {}
    for operation, values in durations.items():
        values.sort()
        if values:
            index = 0.95 * (len(values) - 1)
            lower = int(index)
            p95[operation] = round(
                values[lower]
                + (values[min(lower + 1, len(values) - 1)] - values[lower]) * (index - lower),
                3,
            )
    total = sum(statuses.values())
    errors = sum(value for status, value in statuses.items() if status.startswith("5"))
    return {
        "requests": dict(counts),
        "http_statuses": dict(statuses),
        "success_p95_ms": p95,
        "http_5xx_rate": errors / total if total else None,
        "transport_errors": statuses["0"],
        "unexpected_responses": dict(unexpected),
        "first_request": first_request.isoformat() if first_request else None,
        "last_request": last_request.isoformat() if last_request else None,
    }


def summarize_results(output, project, metadata=None):
    result = summarize_metrics(output / "metrics.jsonl")
    result.update(resource_peaks(output / "resources.jsonl", project))
    if not result["first_request"] or not result["last_request"]:
        raise RuntimeError("No completed HTTP requests in the measurement")
    summary = (output / "k6-summary.txt").read_text(encoding="utf-8")
    thresholds_passed = (
        all(
            f"✓ '{threshold}'" in summary
            for threshold in ("count==0", "rate<0.01", "p(95)<=500", "p(95)<=300", "rate==0")
        )
        and summary.count("✓ 'p(95)<=300'") == 2
    )
    recovered = metadata is None
    if recovered:
        # The original launcher crashed before saving its timestamps and exit code.
        # Request timestamps bound the actual measurement in the saved k6 stream.
        metadata = {
            "k6_exit_code": None,
            "resource_errors": None,
            "started": result["first_request"],
            "finished": result["last_request"],
        }
    result.update(metadata)
    result.update(
        recovered_from_raw_evidence=recovered,
        thresholds_passed=thresholds_passed,
        oom_events=len((output / "oom-events.jsonl").read_text(encoding="utf-8").splitlines()),
        image=(output / "image.txt").read_text(encoding="utf-8").strip(),
        resource_limits=json.loads((output / "resource-limits.json").read_text(encoding="utf-8")),
    )
    outcome = (output / "container-outcomes.txt").read_text(encoding="utf-8")
    expected_counts = {"ingest": 3000, "usage": 1800, "quota": 1200}
    result["planned_requests"] = expected_counts
    # k6 can schedule one additional iteration per scenario at the duration boundary.
    result["workload_complete"] = (
        all(
            expected <= result["requests"].get(key, 0) <= expected + 1
            for key, expected in expected_counts.items()
        )
        and not result["requests"].get("dropped", 0)
        and not result["unexpected_responses"]
    )
    result["performance_pass"] = (
        result["workload_complete"]
        and thresholds_passed
        and len(result["success_p95_ms"]) == 3
        and all(
            result["success_p95_ms"][op] <= limit
            for op, limit in {"ingest": 500, "usage": 300, "quota": 300}.items()
        )
        and result["http_5xx_rate"] is not None
        and result["http_5xx_rate"] < 0.01
    )
    started = datetime.fromisoformat(result["started"])
    finished = datetime.fromisoformat(result["finished"])
    result["resources_pass"] = (
        not result["resource_errors"]
        and result["samples"] > 1
        and (datetime.fromisoformat(result["first_sample"]) - started).total_seconds() <= 15
        and (finished - datetime.fromisoformat(result["last_sample"])).total_seconds() <= 15
        and not result["oom_events"]
        and "OOMKilled=true" not in outcome
        and result["peaks"]["combined_memory_mib"] <= 4096
    )
    save(output / "results.json", result)
    print(json.dumps(result, indent=2))
    print(f"Evidence: {output}")
    if result["k6_exit_code"] or not result["performance_pass"] or not result["resources_pass"]:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--bench", type=Path)
    source.add_argument(
        "--summarize", type=Path, help="Rebuild results from an existing run folder"
    )
    args = parser.parse_args()
    if args.summarize:
        output = args.summarize.resolve()
        metadata_path = output / "run-metadata.json"
        metadata = (
            json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata_path.exists()
            else None
        )
        summarize_results(output, output.parent.name, metadata)
        return
    bench = args.bench.resolve()
    project = bench.name
    if not re.fullmatch(r"meterly-perf-[0-9a-f]{8}", project):
        parser.error("Use the meterly-perf project directory created by the load-test guide")
    ids = [
        docker(
            "ps",
            "--filter",
            f"label=com.docker.compose.project={project}",
            "--filter",
            f"label=com.docker.compose.service={service}",
            "--format",
            "{{.ID}}",
        )
        for service in ("api", "db")
    ]
    if any(not value or "\n" in value for value in ids):
        raise RuntimeError("Start the benchmark API and database first")
    count_query = (
        "SELECT (SELECT count(*) FROM workspaces), (SELECT count(*) FROM customers), "
        "(SELECT count(*) FROM meters), (SELECT count(*) FROM quotas), "
        "(SELECT count(*) FROM usage_events), "
        "(SELECT count(*) FROM usage_events WHERE occurred_at >= "
        "date_trunc('month', now(), 'UTC') AND occurred_at <= now());"
    )
    counts = docker(
        "exec",
        ids[1],
        "psql",
        "-U",
        "meterly",
        "-d",
        "meterly",
        "-At",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        count_query,
    )
    if counts != "100|1000|200|2000|100000|100000":
        raise RuntimeError(f"Expected fresh current-month fixture, found {counts}")
    output = bench / ("results-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S"))
    output.mkdir()
    image = docker("inspect", "--format", "{{.Config.Image}}", ids[0])
    limits = {}
    for service, container in zip(("api", "db"), ids, strict=True):
        config = json.loads(docker("inspect", "--format", "{{json .HostConfig}}", container))
        limits[service] = {
            "cpu": config["NanoCpus"] / 1e9,
            "memory_mib": config["Memory"] / 1024**2,
        }
    save(output / "resource-limits.json", limits)
    if limits != {"api": {"cpu": 1, "memory_mib": 1024}, "db": {"cpu": 1, "memory_mib": 3072}}:
        raise RuntimeError(f"Unexpected container resource limits: {limits}")
    (output / "image.txt").write_text(image + "\n", encoding="utf-8")
    (output / "fixture-counts.txt").write_text(counts + "\n", encoding="utf-8")
    (output / "docker-host.txt").write_text(
        docker("info", "--format", "OS={{.OSType}} CPU={{.NCPU}} RAM_bytes={{.MemTotal}}")
        + "\n"
        + docker("compose", "version")
        + "\n",
        encoding="utf-8",
    )
    subprocess.run(["docker", "pull", "grafana/k6:latest"], check=True)
    k6_image = docker(
        "image", "inspect", "--format", "{{index .RepoDigests 0}}", "grafana/k6:latest"
    )
    (output / "k6-version.txt").write_text(
        k6_image + "\n" + docker("run", "--rm", k6_image, "version") + "\n", encoding="utf-8"
    )
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        f"{project}_default",
        "--mount",
        f"type=bind,source={HERE / 'load.js'},target=/load.js,readonly",
        "--mount",
        f"type=bind,source={output},target=/results",
    ]
    print("Warming up for two minutes...", flush=True)
    if run_logged(
        [*command, k6_image, "run", "--env", "PHASE=warmup", "/load.js"], output / "warmup.txt"
    ):
        raise RuntimeError("Warm-up failed. See warmup.txt and prepare a fresh fixture.")
    print("Measuring for ten minutes...", flush=True)
    started = datetime.now(UTC)
    stop = threading.Event()
    errors = []
    monitor = threading.Thread(
        target=sample_resources, args=(ids, output / "resources.jsonl", stop, errors)
    )
    monitor.start()
    try:
        exit_code = run_logged(
            [
                *command,
                k6_image,
                "run",
                "--env",
                "PHASE=measure",
                "--out",
                "json=/results/metrics.jsonl",
                "/load.js",
            ],
            output / "k6-summary.txt",
        )
    finally:
        stop.set()
        monitor.join()
    finished = datetime.now(UTC)
    oom = docker(
        "events",
        "--since",
        started.isoformat(),
        "--until",
        finished.isoformat(),
        "--filter",
        f"label=com.docker.compose.project={project}",
        "--filter",
        "event=oom",
        "--format",
        "{{json .}}",
    )
    (output / "oom-events.jsonl").write_text(oom, encoding="utf-8")
    outcome = docker(
        "inspect",
        "--format",
        "{{.Name}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}",
        *ids,
    )
    (output / "container-outcomes.txt").write_text(outcome + "\n", encoding="utf-8")
    metadata = {
        "k6_exit_code": exit_code,
        "resource_errors": errors,
        "started": started.isoformat(),
        "finished": finished.isoformat(),
    }
    save(output / "run-metadata.json", metadata)
    summarize_results(output, project, metadata)


if __name__ == "__main__":
    main()
