
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from backend.monitoring.logger import get_logger


logger = get_logger("payment")


@dataclass(frozen=True)
class PaymentResult:
    transaction_id: str
    status: str
    amount: Decimal


class PaymentError(Exception):
    pass


def process_payment(
    amount: Decimal,
    simulate_failure: bool = False
) -> PaymentResult:
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Payment amount must be positive")

    logger.info(
        "Processing payment",
        extra={"event": "payment_started"}
    )

    if simulate_failure:
        logger.error(
            "Payment gateway is unavailable",
            extra={"event": "payment_failed"}
        )
        raise PaymentError("Payment gateway is unavailable")

    payment = PaymentResult(
        transaction_id=uuid4().hex,
        status="completed",
        amount=amount
    )

    logger.info(
        "Payment completed",
        extra={"event": "payment_completed"}
    )

    return payment
