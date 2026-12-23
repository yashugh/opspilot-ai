
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_home():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["project"] == "OpsPilot AI"
    assert response.json()["version"] == "0.1.0"


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "opspilot-backend"


def test_invalid_endpoint():
    response = client.get("/invalid")

    assert response.status_code == 404


def test_create_order():
    response = client.post("/orders", json={
        "customer_id": "CUST-001",
        "amount": 49.99
    })

    assert response.status_code == 201

    order = response.json()

    assert order["customer_id"] == "CUST-001"
    assert order["amount"] == 49.99
    assert order["status"] == "confirmed"
    assert order["order_id"]
    assert order["transaction_id"]


def test_payment_gateway_failure():
    response = client.post("/orders", json={
        "customer_id": "CUST-002",
        "amount": 129.99,
        "simulate_failure": True
    })

    assert response.status_code == 503
    assert response.json()["detail"] == "Payment gateway is unavailable"


def test_negative_order_amount():
    response = client.post("/orders", json={
        "customer_id": "CUST-003",
        "amount": -10
    })

    assert response.status_code == 422


def test_missing_customer_id():
    response = client.post("/orders", json={
        "amount": 25.00
    })

    assert response.status_code == 422


def test_blank_customer_id():
    response = client.post("/orders", json={
        "customer_id": "   ",
        "amount": 25.00
    })

    assert response.status_code == 400


def test_orders_have_unique_ids():
    payload = {
        "customer_id": "CUST-004",
        "amount": 25.00
    }

    first = client.post("/orders", json=payload)
    second = client.post("/orders", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201

    assert first.json()["order_id"] != second.json()["order_id"]
    assert first.json()["transaction_id"] != second.json()["transaction_id"]
