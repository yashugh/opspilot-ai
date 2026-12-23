import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .diagnosis import diagnose

ROOT = Path(__file__).parent


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(timeout=0.5, trust_env=False) as client:
        app.state.client = client
        app.state.slots = asyncio.Semaphore(6)
        yield


app = FastAPI(title="OpsPilot failure lab", lifespan=lifespan)


app.state.services = {"inventory": "http://127.0.0.1:18101",
                      "payment": "http://127.0.0.1:18102"}
app.state.save = None


class Scenario(BaseModel):
    fault: Literal["inventory", "payment", "slow", "healthy"]


async def checkout(client, services, fault):
    request_id = uuid4().hex
    events = []
    start = perf_counter()

    def record(service, event, message):
        events.append(dict(sequence=len(events) + 1, service=service, event=event,
                           message=message, timestamp=datetime.now(timezone.utc).isoformat(),
                           elapsed_ms=round((perf_counter() - start) * 1000, 2)))

    record("order", "started", "Checkout received")
    for name, url in services.items():
        action = "unavailable" if fault == name else "ok"
        if fault == "slow" and name == "payment":
            action = "delay"
        record(name, "called", "Request sent")
        try:
            response = await client.post(f"{url}/{action}", headers={"X-Request-ID": request_id})
        except httpx.TimeoutException:
            record(name, "timeout", "No response within 500 ms")
        except httpx.RequestError:
            record(name, "transport_error", "Transport error")
        else:
            if response.headers.get("X-Request-ID") != request_id:
                record(name, "unverified", "Response correlation failed")
            elif response.status_code == 204:
                record(name, "success", "HTTP 204 received")
                continue
            elif response.status_code == 503:
                record(name, "unavailable", "HTTP 503 received")
            else:
                record(name, "unexpected", f"HTTP {response.status_code} received")
        record("order", "failed", "Checkout failed")
        return request_id, 503, events
    record("order", "confirmed", "Order confirmed")
    return request_id, 201, events


@app.get("/")
def dashboard():
    return FileResponse(ROOT / "index.html")


@app.post("/runs")
async def run(scenario: Scenario, request: Request):
    state = request.app.state
    async with state.slots:
        request_id, status, events = await checkout(state.client, state.services, scenario.fault)
    incident_id = None
    if status == 503 and state.save:
        incident_id = await asyncio.to_thread(state.save, request_id, events)
    return {"incident_id": incident_id, "request_id": request_id, "status": status, "events": events,
            "finding": diagnose(events) if status == 503 else None}
