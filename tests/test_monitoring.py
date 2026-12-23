from unittest.mock import patch

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.monitoring.middleware import track_request


app = FastAPI()
app.middleware("http")(track_request)

client = TestClient(app)
detector = "backend.monitoring.middleware.detect_incident"


@app.get("/outage")
async def outage():
    raise HTTPException(503, "Payment gateway is unavailable")


@app.get("/crash")
async def crash():
    raise ValueError("Original application error")


def test_write_failure_preserves_response():
    with patch(detector, side_effect=ConnectionError()) as detect:
        response = client.get("/outage")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Payment gateway is unavailable"
    }

    detect.assert_called_once_with(
        request_id=response.headers["X-Request-ID"],
        method="GET",
        path="/outage",
        status_code=503
    )


def test_client_error_skips_detector():
    with patch(detector) as detect:
        assert client.get("/missing").status_code == 404

    detect.assert_not_called()


def test_write_failure_preserves_original_exception():
    with patch(detector, side_effect=ConnectionError()) as detect:
        with pytest.raises(ValueError, match="Original application error"):
            client.get("/crash")

    detect.assert_called_once()
    assert detect.call_args.kwargs["status_code"] == 500