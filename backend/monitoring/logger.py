
import json
import logging
from datetime import datetime, timezone

from backend.monitoring.context import request_id


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "service": record.name,
            "message": record.getMessage()
        }

        current_request = request_id.get()

        if current_request:
            entry["request_id"] = current_request

        for field in ("event", "duration_ms", "status_code"):
            if hasattr(record, field):
                entry[field] = getattr(record, field)

        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(entry)


def get_logger(service: str) -> logging.Logger:
    logger = logging.getLogger(f"opspilot.{service}")

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)

    logger.setLevel(logging.INFO)
    logger.propagate = False

    return logger
