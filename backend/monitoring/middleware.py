
from time import perf_counter
from uuid import uuid4

from fastapi import Request

from backend.monitoring.context import request_id
from backend.monitoring.logger import get_logger


logger = get_logger("api")


async def track_request(request: Request, call_next):
    current_id = uuid4().hex
    token = request_id.set(current_id)
    started_at = perf_counter()

    try:
        response = await call_next(request)
        duration = round((perf_counter() - started_at) * 1000, 2)

        response.headers["X-Request-ID"] = current_id

        logger.log(
            40 if response.status_code >= 500 else 20,
            f"{request.method} {request.url.path}",
            extra={
                "event": "request_completed",
                "status_code": response.status_code,
                "duration_ms": duration
            }
        )

        return response

    except Exception:
        logger.exception(
            "Unhandled request error",
            extra={"event": "request_failed", "status_code": 500}
        )
        raise

    finally:
        request_id.reset(token)
