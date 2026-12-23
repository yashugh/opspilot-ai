"""Measure the local checkout lab and check its stored evidence and groups."""
import argparse
import asyncio
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import httpx

FAULTS = {
    "inventory": ("inventory", "unavailable"),
    "payment": ("payment", "unavailable"),
    "slow": ("payment", "timeout"),
}
SCENARIOS = ("healthy", *FAULTS)


@contextmanager
def isolated_database():
    """Use committed transactions on independent connections in a private schema."""
    from sqlalchemy import event
    from sqlalchemy.orm import sessionmaker
    from backend.database import engine
    from backend.incidents import repository

    if engine.url.host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Use a local development database for the benchmark.")

    schema = "bench_" + uuid4().hex
    tables = ("incidents", "incident_history", "incident_evidence")
    with engine.begin() as conn:
        conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
        for table in tables:
            conn.exec_driver_sql(
                f"CREATE TABLE {schema}.{table} (LIKE public.{table} INCLUDING ALL)"
            )
            if table != "incidents":
                conn.exec_driver_sql(
                    f"ALTER TABLE {schema}.{table} ADD FOREIGN KEY (incident_id) "
                    f"REFERENCES {schema}.incidents(incident_id)"
                )

    try:
        sessions = sessionmaker(bind=engine)

        @event.listens_for(sessions, "after_begin")
        def set_schema(session, transaction, connection):
            connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}")

        with patch.object(repository, "SessionLocal", sessions):
            yield sessions
    finally:
        # Drop only the tables created by this invocation. Never cascade.
        with engine.begin() as conn:
            for table in reversed(tables):
                conn.exec_driver_sql(f"DROP TABLE {schema}.{table}")
            conn.exec_driver_sql(f"DROP SCHEMA {schema}")


@dataclass
class Result:
    scenario: str
    ms: float
    data: dict
    error: str | None = None


def latency(values):
    ordered = sorted(values)

    def percentile(p):
        return round(ordered[math.ceil(len(ordered) * p / 100) - 1], 2)

    return {"n": len(values), "mean_ms": round(statistics.mean(values), 2),
            "p95_ms": percentile(95), "p99_ms": percentile(99)}


async def measure(app, count, concurrency):
    jobs = list(SCENARIOS) * (count // 4)
    random.Random(42).shuffle(jobs)
    slots = asyncio.Semaphore(concurrency)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://lab") as client:
        async def checkout(scenario):
            async with slots:
                start = perf_counter()
                response = await client.post("/runs", json={"fault": scenario})
                elapsed = (perf_counter() - start) * 1000
                if response.status_code != 200:
                    return Result(scenario, elapsed, {}, f"Lab HTTP {response.status_code}")
                return Result(scenario, elapsed, response.json())

        warmup = await checkout("healthy")
        if warmup.data.get("status") != 201:
            raise RuntimeError("Healthy control failed. Check both lab containers and ports.")
        start = perf_counter()
        results = await asyncio.gather(*(checkout(job) for job in jobs))
        return results, perf_counter() - start


def validate(results, summary, records, evidence, history):
    errors = Counter()
    expected_groups = defaultdict(set)
    seen_requests = set()
    expected_records = {}
    for run in results:
        if run.error:
            errors[run.error] += 1
            continue
        data = run.data
        request = data["request_id"]
        if not request or request in seen_requests:
            errors["missing or duplicate request ID"] += 1
        seen_requests.add(request)
        incident = data["incident_id"]
        if run.scenario == "healthy":
            if data["status"] != 201 or incident or data["finding"]:
                errors["unexpected healthy outcome"] += 1
            continue

        key = FAULTS[run.scenario]
        if data["status"] != 503 or not incident:
            errors["missing failed checkout or incident"] += 1
            continue
        if incident in expected_records:
            errors["reused incident ID"] += 1
        expected_groups[key].add(incident)
        expected_records[incident] = request

        finding = data["finding"] or {}
        culprit = 3 if run.scenario == "inventory" else 5
        if finding.get("service") != key[0] or finding.get("evidence") != [culprit]:
            errors["wrong diagnosis or citation"] += 1

        trace = [(e["sequence"], e["service"], e["event"]) for e in data["events"]]
        if len(trace) != culprit + 1 or trace[culprit - 1] != (culprit, *key):
            errors["unexpected fault trace"] += 1
        if evidence.get(incident) != trace:
            errors["stored trace differs"] += 1

    if records != expected_records:
        errors["stored request mapping differs"] += 1
    if Counter(history) != Counter(expected_records.keys()):
        errors["incorrect opening history"] += 1
    if set(evidence) != set(expected_records):
        errors["missing or extra stored traces"] += 1
    if summary["truncated"] or summary["incident_count"] != len(expected_records):
        errors["incomplete summary"] += 1
    groups = summary["groups"]
    if len(groups) != len(expected_groups):
        errors["wrong number of groups"] += 1
    seen_groups = set()
    for group in groups:
        key = group["dependency"], group["symptom"]
        ids = group["incident_ids"]
        if (key in seen_groups or set(ids) != expected_groups.get(key)
                or len(ids) != len(set(ids)) or group["occurrences"] != len(ids)):
            errors["incorrect group membership"] += 1
        seen_groups.add(key)
    return errors


def read_back(sessions):
    from sqlalchemy import select
    from backend.incidents.tables import IncidentRecord as I, IncidentHistory as H
    from backend.incidents.tables import IncidentEvidence as E

    with sessions() as session:
        records = dict(session.execute(select(I.incident_id, I.request_id)).all())
        history = list(session.scalars(select(H.incident_id).where(
            H.previous_status.is_(None), H.new_status == "open")))
        evidence = defaultdict(list)
        query = select(E.incident_id, E.sequence, E.service, E.event).order_by(
            E.incident_id, E.sequence)
        for incident, sequence, service, event in session.execute(query):
            evidence[incident].append((sequence, service, event))
    return records, evidence, history


async def benchmark(count, concurrency):
    from fastapi import FastAPI
    from backend.incidents.group_routes import router
    from opspilot_lab.integrated import app

    api = FastAPI()
    api.include_router(router)
    with isolated_database() as sessions:
        async with app.router.lifespan_context(app):
            results, elapsed = await measure(app, count, concurrency)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api),
                                     base_url="http://api") as client:
            start = perf_counter()
            response = await client.get("/incident-groups", params={"limit": count})
            group_ms = (perf_counter() - start) * 1000
            response.raise_for_status()
            summary = response.json()

        records, evidence, history = read_back(sessions)
        errors = validate(results, summary, records, evidence, history)
        report = {
            "requests": count, "concurrency": concurrency,
            "elapsed_seconds": round(elapsed, 3),
            "completed_per_second": round(count / elapsed, 2),
            "all": latency([r.ms for r in results]),
            "by_scenario": {s: latency([r.ms for r in results if r.scenario == s])
                            for s in SCENARIOS},
            "stored_incidents": len(records),
            "stored_events": sum(map(len, evidence.values())),
            "group_query_ms": round(group_ms, 2),
            "groups": [[g["dependency"], g["symptom"], g["occurrences"]]
                       for g in summary["groups"]],
            "errors": dict(errors), "passed": not errors,
        }
    print(json.dumps(report, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, choices=[20, 100, 400], default=20)
    parser.add_argument("--concurrency", type=int, choices=[1, 2, 4, 6], default=4)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(benchmark(args.requests, args.concurrency)))
