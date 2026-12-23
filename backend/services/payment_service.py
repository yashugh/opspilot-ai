
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4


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

    if simulate_failure:
        raise PaymentError("Payment gateway is unavailable")

    return PaymentResult(
        transaction_id=uuid4().hex,
        status="completed",
        amount=amount
    )
