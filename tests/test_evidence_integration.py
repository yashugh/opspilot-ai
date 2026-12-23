from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.monitoring.evidence import (
    get_events,
    start_collection,
    stop_collection
)
from backend.monitoring.logger import get_logger
from backend.services.order_service import create_order
from backend.services.payment_service import PaymentError


client = TestClient(app)


def test_successful_order_collects_events():
    token = start_collection()

    try:
        create_order("CUST-500", Decimal("49.99"))

        assert [item.event for item in get_events()] == [
            "order_started",
            "payment_started",
            "payment_completed",
            "order_confirmed"
        ]
    finally:
        stop_collection(token)


def test_failed_order_collects_events():
    token = start_collection()

    try:
        with pytest.raises(PaymentError):
            create_order(
                "CUST-501",
                Decimal("99.99"),
                simulate_failure=True
            )

        assert [item.event for item in get_events()] == [
            "order_started",
            "payment_started",
            "payment_failed",
            "order_failed"
        ]
    finally:
        stop_collection(token)


def test_unrelated_logs_are_excluded():
    token = start_collection()

    try:
        logger = get_logger("api")
        logger.info(
            "Health check completed",
            extra={"event": "health_check"}
        )

        assert get_events() == ()
    finally:
        stop_collection(token)


def test_incident_detector_receives_request_evidence():
    captured = []

    def capture_evidence(**kwargs):
        captured.extend(get_events())

    with patch(
        "backend.monitoring.middleware.detect_incident",
        side_effect=capture_evidence
    ):
        response = client.post(
            "/orders",
            json={
                "customer_id": "CUST-502",
                "amount": 149.99,
                "simulate_failure": True
            }
        )

    assert response.status_code == 503

    assert [item.event for item in captured] == [
        "order_started",
        "payment_started",
        "payment_failed",
        "order_failed"
    ]


def test_service_names_are_preserved():
    token = start_collection()

    try:
        create_order("CUST-503", Decimal("29.99"))

        services = [item.service for item in get_events()]

        assert services == [
            "order",
            "payment",
            "payment",
            "order"
        ]
    finally:
        stop_collection(token)