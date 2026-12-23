
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from backend.monitoring.logger import get_logger
from backend.services.payment_service import PaymentError, process_payment


logger = get_logger("order")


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

    logger.info(
        "Creating order",
        extra={"event": "order_started"}
    )

    try:
        payment = process_payment(amount, simulate_failure)
    except PaymentError:
        logger.warning(
            "Order could not be confirmed because payment failed",
            extra={"event": "order_failed"}
        )
        raise

    order = Order(
        order_id=uuid4().hex,
        customer_id=customer_id,
        amount=amount,
        status="confirmed",
        transaction_id=payment.transaction_id
    )

    logger.info(
        "Order confirmed",
        extra={"event": "order_confirmed"}
    )

    return order
