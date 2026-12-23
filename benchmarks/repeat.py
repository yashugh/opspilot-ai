"""Repeat the 400-checkout lab experiment and report per-configuration medians."""
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

# Each concurrency level runs first, second and last once.
ORDER = (1, 4, 6, 4, 6, 1, 6, 1, 4)
EXPECTED = [
    ["inventory", "unavailable", 100],
    ["payment", "timeout", 100],
    ["payment", "unavailable", 100],
]


def valid(run, level):
    return (
        run["passed"] is True and not run["errors"]
        and run["concurrency"] == level
        and run["requests"] == run["all"]["n"] == 400
        and all(run["by_scenario"][key]["n"] == 100
                for key in ("healthy", "inventory", "payment", "slow"))
        and run["stored_incidents"] == 300
        and run["stored_events"] == 1600
        and sorted(run["groups"]) == EXPECTED
    )


def report(runs, environment):
    if len(runs) != len(ORDER) or not all(valid(r, c) for r, c in zip(runs, ORDER)):
        raise ValueError("A complete passing set of nine runs is required.")
    lines = [
        "# Checkout concurrency benchmark", "", environment, "",
        "Each row shows medians of three local runs, with 400 checkouts per run. "
        "The range shows the lowest and highest observed throughput.", "",
        "| Concurrency | Runs | Requests/s | Range | Seconds | Mean ms | P95 ms | P99 ms | Healthy P95 ms |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for level in sorted(set(ORDER)):
        batch = [r for r in runs if r["concurrency"] == level]
        rates = [r["completed_per_second"] for r in batch]
        seconds = median(r["elapsed_seconds"] for r in batch)
        healthy = median(r["by_scenario"]["healthy"]["p95_ms"] for r in batch)
        mean, p95, p99 = [median(r["all"][m] for r in batch)
                          for m in ("mean_ms", "p95_ms", "p99_ms")]
        lines.append(
            f"| {level} | 3 | {median(rates):.2f} | {min(rates):.2f}–{max(rates):.2f} "
            f"| {seconds:.3f} | {mean:.2f} | {p95:.2f} | {p99:.2f} | {healthy:.2f} |"
        )
    lines.extend([
        "", "## Workload and checks", "",
        "Every run included 100 healthy checkouts, 100 inventory failures, 100 payment "
        "failures and 100 intentional payment timeouts. All nine runs passed the "
        "validation checks. Each stored 300 incidents and 1,600 evidence events in "
        "an isolated schema. The grouping API returned three groups of 100 after writes completed.",
        "", "## Method and limits", "",
        "Run `python -m benchmarks.repeat` with the local database and both workers running. "
        "The order rotates to reduce bias from running one level first. The same seeded mix "
        "runs each time. Each numbered JSON file contains one benchmark result.",
        "", "The client calls FastAPI in process. Timings include HTTP calls to local "
        "dependencies and database writes. They exclude the inbound network, Uvicorn, "
        "the wait for a client slot and the subsequent group query. Percentiles use nearest "
        "rank within each run. Intentional timeouts influence the combined latency distribution. "
        "These results describe this synthetic workload on one machine.", "",
    ])
    return "\n".join(lines)


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("benchmarks/results") / stamp
    folder.mkdir(parents=True)
    environment = (f"{stamp} · Python {platform.python_version()} · "
                   f"{platform.system()} {platform.release()} · {platform.machine()}")
    print(f"Saving results to {folder}", flush=True)
    runs = []
    for i, level in enumerate(ORDER, 1):
        print(f"Run {i}/{len(ORDER)} at concurrency {level}", flush=True)
        result = subprocess.run(
            [sys.executable, "-m", "benchmarks.checkouts", "--requests", "400",
             "--concurrency", str(level)],
            stdout=subprocess.PIPE, text=True,
        )
        if not result.stdout.strip():
            raise SystemExit("Benchmark stopped. See the error above.")
        try:
            run = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise SystemExit("Expected JSON from benchmarks.checkouts. Run it separately to diagnose.")
        path = folder / f"{i:02d}-c{level}.json"
        path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
        if result.returncode or not valid(run, level):
            raise SystemExit(f"Validation failed. Inspect {path} before comparing timings.")
        runs.append(run)
    summary = report(runs, environment)
    (folder / "README.md").write_text(summary, encoding="utf-8")
    print(summary.replace("–", "-").replace("·", "-"))


if __name__ == "__main__":
    main()
