
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from backend.services.payment_service import process_payment


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    amount: Decimal
    status: str
    transaction_id: str


def create_order(
    customer_id: str,
    amount: Decimal,
    simulate_failure: bool = False
) -> Order:
    if not customer_id.strip():
        raise ValueError("Customer ID is required")

    payment = process_payment(amount, simulate_failure)

    return Order(
        order_id=uuid4().hex,
        customer_id=customer_id,
        amount=amount,
        status="confirmed",
        transaction_id=payment.transaction_id
    )
