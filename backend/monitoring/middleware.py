import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from backend.incidents.detector import detect_incident
from backend.monitoring.context import request_id
from backend.monitoring.evidence import (
    start_collection,
    stop_collection
)
from backend.monitoring.logger import get_logger


logger = get_logger("api")


async def record_failure(
    request: Request,
    current_id: str,
    status: int
):
    try:
        await run_in_threadpool(
            detect_incident,
            request_id=current_id,
            method=request.method,
            path=request.url.path,
            status_code=status
        )
    except Exception as error:
        logger.error(
            "Incident recording failed (%s)", type(error).__name__,
            extra={
                "event": "incident_write_failed",
                "status_code": status
            }
        )


async def track_request(request: Request, call_next):
    current_id = uuid4().hex
    request_token = request_id.set(current_id)
    evidence_token = start_collection()
    started_at = perf_counter()

    try:
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "Unhandled request error",
                extra={"event": "request_failed", "status_code": 500}
            )
            await record_failure(request, current_id, 500)
            raise

        response.headers["X-Request-ID"] = current_id
        status = response.status_code

        if 500 <= status < 600:
            await record_failure(request, current_id, status)

        logger.log(
            logging.ERROR if status >= 500 else logging.INFO,
            f"{request.method} {request.url.path}",
            extra={
                "event": "request_completed",
                "status_code": status,
                "duration_ms": round(
                    (perf_counter() - started_at) * 1000, 2
                )
            }
        )

        return response

    finally:
        stop_collection(evidence_token)
        request_id.reset(request_token)