import asyncio

from backend.monitoring.evidence import (
    MAX_EVENTS,
    get_events,
    record_event,
    start_collection,
    stop_collection
)


def test_empty_collection():
    token = start_collection()

    try:
        assert get_events() == ()
    finally:
        stop_collection(token)


def test_record_event():
    token = start_collection()

    try:
        record_event(
            "payment",
            "payment_failed",
            "ERROR",
            "Payment gateway unavailable"
        )

        events = get_events()

        assert len(events) == 1
        assert events[0].service == "payment"
        assert events[0].event == "payment_failed"
        assert events[0].level == "ERROR"
        assert events[0].timestamp.tzinfo is not None
    finally:
        stop_collection(token)


def test_event_order():
    token = start_collection()

    try:
        record_event("order", "order_started", "INFO", "Creating order")
        record_event("payment", "payment_started", "INFO", "Processing")
        record_event("payment", "payment_failed", "ERROR", "Unavailable")

        assert [item.event for item in get_events()] == [
            "order_started",
            "payment_started",
            "payment_failed"
        ]
    finally:
        stop_collection(token)


def test_collection_cleanup():
    token = start_collection()

    try:
        record_event("order", "order_started", "INFO", "Creating order")
    finally:
        stop_collection(token)

    assert get_events() == ()


def test_ignore_events_outside_request():
    record_event("payment", "payment_failed", "ERROR", "Unavailable")

    assert get_events() == ()


def test_event_limit():
    token = start_collection()

    try:
        for index in range(MAX_EVENTS + 20):
            record_event("api", "request", "INFO", str(index))

        assert len(get_events()) == MAX_EVENTS
    finally:
        stop_collection(token)


def test_concurrent_requests_are_isolated():
    async def collect(service):
        token = start_collection()

        try:
            record_event(service, "started", "INFO", "Processing")
            await asyncio.sleep(0)
            return get_events()
        finally:
            stop_collection(token)

    async def run():
        return await asyncio.gather(
            collect("order"),
            collect("payment")
        )

    order_events, payment_events = asyncio.run(run())

    assert len(order_events) == 1
    assert len(payment_events) == 1

    assert order_events[0].service == "order"
    assert payment_events[0].service == "payment"